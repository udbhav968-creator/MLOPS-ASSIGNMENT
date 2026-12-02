"""
MP290 prediction service.

  POST /predict        -> {"entries_per_hour": <float>}
  POST /predict/batch  -> {"count": n, "predictions": [...]}  (up to 500 items)
  GET  /health         -> {"status": "ok", ...}
  GET  /metrics        -> request, prediction and latency counters
  GET  /stats          -> model results from reports/findings.yaml
  GET  /monitor        -> live drift of recent requests vs the training data
  GET  /monitor/ui     -> monitoring dashboard (auto-refreshing page)

The client's two rules live in the request schema, so a bad request is
rejected with 422 by pydantic and never reaches the model:
  1. nearby_offices above 150 is impossible   -> Field(le=150)
  2. ticket_price_rs below 5 is a typing error -> Field(ge=5)
"""

import json
import logging
import os
import re
import sys
import threading
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import joblib
import pandas as pd
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from app.monitoring import LiveMonitor, load_profile

MODEL_PATH = Path(os.getenv("MODEL_PATH", Path(__file__).resolve().parents[1] / "models" / "model.joblib"))
if not MODEL_PATH.exists():
    for _alt in [
        Path(__file__).resolve().parents[1] / "api" / "model.joblib",
        Path(__file__).resolve().parent / "model.joblib",
        Path.cwd() / "models" / "model.joblib",
        Path.cwd() / "api" / "model.joblib"
    ]:
        if _alt.exists():
            MODEL_PATH = _alt
            break
MODEL_VERSION = os.getenv("MODEL_VERSION", "champion")
MAX_BATCH = 500                                   # largest batch one request may send
REQUEST_ID_PATTERN = re.compile(r"[A-Za-z0-9._-]{1,64}")
MONITOR_WINDOW = int(os.getenv("MONITOR_WINDOW", "1000"))
MONITOR_MIN_SAMPLES = int(os.getenv("MONITOR_MIN_SAMPLES", "200"))


# ---------- JSON logging: one line per event, to stdout, no personal data ----------
class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        entry = {"time": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
                 "level": record.levelname, "logger": record.name,
                 "message": record.getMessage()}
        entry.update(getattr(record, "extra_fields", {}))
        return json.dumps(entry)


class StdoutHandler(logging.StreamHandler):
    """Always writes to the current sys.stdout (also when a test captures it)."""

    @property
    def stream(self):
        return sys.stdout

    @stream.setter
    def stream(self, _value):
        pass


logger = logging.getLogger("mp290-api")
if not logger.handlers:
    handler = StdoutHandler()
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
logger.setLevel(logging.INFO)
logger.propagate = False


# ---------- request / response schema ----------
class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")          # exactly these fields, nothing else

    hour: int = Field(..., ge=0, le=23, description="hour of the day")
    nearby_offices: int = Field(..., ge=0, le=150, description="offices within 1 km; >150 impossible")
    temp_c: float = Field(..., description="temperature, deg C")
    rain_mm: float = Field(..., ge=0, description="rain in the last hour, mm")
    feeder_buses: int = Field(..., ge=0, description="feeder buses arriving")
    ticket_price_rs: float = Field(..., ge=5, description="average fare, rupees; <5 is a typo")
    day_type: Literal["weekday", "weekend", "holiday"]
    line: Literal["Red Line", "Blue Line", "Yellow Line"]


class PredictResponse(BaseModel):
    entries_per_hour: float
    model_version: str


class BatchPredictRequest(BaseModel):
    """Many station-hours in one call. Every item obeys the same rules as /predict."""
    model_config = ConfigDict(extra="forbid")

    items: list[PredictRequest] = Field(..., min_length=1, max_length=MAX_BATCH)


class BatchPredictResponse(BaseModel):
    count: int
    predictions: list[float]
    model_version: str


def log_event(message: str, level: int = logging.INFO, **fields) -> None:
    """Write one JSON line. Only technical fields: never a person's details."""
    logger.log(level, message, extra={"extra_fields": {"event": message, **fields}})


# ---------- in-memory service metrics (per process; reset on restart) ----------
_metrics_lock = threading.Lock()
METRICS = {"started_at": time.time(), "requests_total": 0, "responses_by_status": {},
           "predictions_total": 0, "rejected_total": 0, "latency_ms_sum": 0.0}


def record_request(status: int, latency_ms: float) -> None:
    with _metrics_lock:
        METRICS["requests_total"] += 1
        key = str(status)
        METRICS["responses_by_status"][key] = METRICS["responses_by_status"].get(key, 0) + 1
        METRICS["latency_ms_sum"] += latency_ms
        if status == 422:
            METRICS["rejected_total"] += 1


def record_predictions(n: int) -> None:
    with _metrics_lock:
        METRICS["predictions_total"] += n


def request_id_of(request: Request) -> str | None:
    return getattr(request.state, "request_id", None)


# ---------- app ----------
model = None
model_meta = None          # {"version": 2, "alias": "champion", ...} from models/model_meta.json
monitor = None             # LiveMonitor; tests can replace `app.main.monitor` directly


def read_model_meta() -> dict | None:
    """Which registry version the model file is (written by the pipeline and mp290.registry)."""
    try:
        with open(MODEL_PATH.with_name("model_meta.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def get_model():
    """Load the champion model once; tests can set `app.main.model` directly."""
    global model, model_meta
    if model is None:
        model = joblib.load(MODEL_PATH)
        model_meta = read_model_meta()
        log_event("model_loaded", path=str(MODEL_PATH), model_version=MODEL_VERSION,
                  registry_version=(model_meta or {}).get("version"))
    return model


def get_monitor() -> LiveMonitor:
    global monitor
    if monitor is None:
        here = Path(__file__).resolve()
        profile = load_profile([here.parents[1] / "reports" / "reference_profile.json",
                                here.parent / "reference_profile.json",
                                Path.cwd() / "reports" / "reference_profile.json"])
        monitor = LiveMonitor(profile, MONITOR_WINDOW, MONITOR_MIN_SAMPLES)
        log_event("monitor_ready", reference_available=profile is not None,
                  window=MONITOR_WINDOW, min_samples=MONITOR_MIN_SAMPLES)
    return monitor


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # load at start-up, so the first real request is not slow and a missing
    # model file shows up in the logs straight away
    try:
        get_model()
    except Exception as err:                       # keep serving /health, log the problem
        log_event("model_load_failed", logging.ERROR, error=str(err))
    yield


app = FastAPI(title="MP290 Metro Station Crowd", version="1.2", lifespan=lifespan)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    # reuse the caller's X-Request-ID if it is safe, otherwise make one, so a
    # request can be followed through every log line it produces
    incoming = request.headers.get("x-request-id", "")
    request_id = incoming if REQUEST_ID_PATTERN.fullmatch(incoming) else uuid.uuid4().hex
    request.state.request_id = request_id
    start = time.perf_counter()
    response = await call_next(request)
    latency_ms = round((time.perf_counter() - start) * 1000, 2)
    response.headers["X-Request-ID"] = request_id
    record_request(response.status_code, latency_ms)
    log_event("request", request_id=request_id, method=request.method,
              path=request.url.path, status=response.status_code, latency_ms=latency_ms)
    return response


@app.exception_handler(RequestValidationError)
async def rejected(request: Request, exc: RequestValidationError):
    # log which fields broke the rules, not the values that were sent
    fields = [".".join(str(p) for p in e["loc"][1:]) for e in exc.errors()]
    log_event("request_rejected", logging.WARNING, request_id=request_id_of(request),
              path=request.url.path, fields=fields)
    return JSONResponse(status_code=422, content={"detail": jsonable(exc.errors())})


def jsonable(errors):
    return [{k: (v if isinstance(v, (str, int, float, list, type(None))) else str(v))
             for k, v in e.items()} for e in errors]


@app.get("/health")
@app.get("/api/health")
def health() -> dict:
    global model
    if model is None:
        try:
            get_model()
        except Exception:
            pass
    return {"status": "ok", "model_loaded": model is not None, "model_version": MODEL_VERSION,
            "registry_version": (model_meta or {}).get("version")}


@app.get("/stats")
@app.get("/api/stats")
def stats() -> dict:
    """Return live system performance and drift metrics dynamically from findings.yaml."""
    findings_path = Path(__file__).resolve().parents[1] / "reports" / "findings.yaml"
    if not findings_path.exists():
        for _alt in [
            Path(__file__).resolve().parent / "findings.yaml",
            Path.cwd() / "reports" / "findings.yaml",
            Path.cwd() / "findings.yaml"
        ]:
            if _alt.exists():
                findings_path = _alt
                break

    # No hard-coded numbers: every value comes from the pipeline's findings.yaml.
    # If the file is missing or unreadable, values are null and the UI shows "-".
    data = {"available": False, "v1_check_mae": None, "v2_check_mae": None,
            "reduction_pct": None, "champion_version": None,
            "most_drifted_feature": None, "worst_served_group": None}
    if not findings_path.exists():
        return data
    try:
        import yaml
        with open(findings_path, encoding="utf-8") as f:
            y = yaml.safe_load(f) or {}
    except Exception as err:
        log_event("stats_read_failed", logging.WARNING, error=str(err))
        return data
    m = y.get("monitoring", {}) or {}
    v1_c, v2_c = m.get("mae_v1_on_check"), m.get("mae_v2_on_check")
    data.update({
        "available": True,
        "v1_check_mae": v1_c,
        "v2_check_mae": v2_c,
        # both MAEs are on the same check set (last 30% of later.csv), so this is a fair comparison
        "reduction_pct": round((v2_c - v1_c) / v1_c * 100, 1) if v1_c and v2_c is not None else None,
        "champion_version": (y.get("tracking", {}) or {}).get("champion_version"),
        "most_drifted_feature": m.get("most_drifted_feature"),
        "worst_served_group": m.get("worst_served_group"),
    })
    return data


@app.post("/predict", response_model=PredictResponse)
@app.post("/api/predict", response_model=PredictResponse)
def predict(req: PredictRequest, request: Request) -> PredictResponse:
    current = get_model()                     # loaded once, outside the timing
    start = time.perf_counter()
    features = pd.DataFrame([req.model_dump()])
    value = float(current.predict(features)[0])
    record_predictions(1)
    get_monitor().record([req.model_dump()], [value])
    log_event("prediction", request_id=request_id_of(request), line=req.line,
              day_type=req.day_type, hour=req.hour, prediction=round(value, 1),
              model_version=MODEL_VERSION,
              latency_ms=round((time.perf_counter() - start) * 1000, 2))
    return PredictResponse(entries_per_hour=round(value, 1), model_version=MODEL_VERSION)


@app.post("/predict/batch", response_model=BatchPredictResponse)
@app.post("/api/predict/batch", response_model=BatchPredictResponse)
def predict_batch(req: BatchPredictRequest, request: Request) -> BatchPredictResponse:
    """Predict up to MAX_BATCH station-hours at once, e.g. a whole day for planning."""
    current = get_model()
    start = time.perf_counter()
    features = pd.DataFrame([item.model_dump() for item in req.items])
    values = [round(float(v), 1) for v in current.predict(features)]
    record_predictions(len(values))
    get_monitor().record(features.to_dict("records"), values)
    lines = features["line"].value_counts().to_dict()
    log_event("batch_prediction", request_id=request_id_of(request), count=len(values),
              lines=lines, model_version=MODEL_VERSION,
              latency_ms=round((time.perf_counter() - start) * 1000, 2))
    return BatchPredictResponse(count=len(values), predictions=values,
                                model_version=MODEL_VERSION)


@app.get("/metrics")
@app.get("/api/metrics")
def metrics() -> dict:
    """Simple service counters for monitoring (per process, reset on restart)."""
    with _metrics_lock:
        requests_total = METRICS["requests_total"]
        return {
            "uptime_seconds": round(time.time() - METRICS["started_at"], 1),
            "requests_total": requests_total,
            "responses_by_status": dict(METRICS["responses_by_status"]),
            "predictions_total": METRICS["predictions_total"],
            "rejected_total": METRICS["rejected_total"],
            "avg_latency_ms": round(METRICS["latency_ms_sum"] / requests_total, 2)
            if requests_total else None,
            "model_loaded": model is not None,
            "model_version": MODEL_VERSION,
        }


@app.get("/monitor")
@app.get("/api/monitor")
def monitor_status() -> dict:
    """Live drift of the recent requests against the training data's reference profile."""
    snap = get_monitor().snapshot()
    snap["model_version"] = MODEL_VERSION
    snap["registry_version"] = (model_meta or {}).get("version")
    return snap


@app.get("/monitor/reference")
@app.get("/api/monitor/reference")
def monitor_reference():
    """The reference profile the monitor compares against (bin edges and shares)."""
    profile = get_monitor().profile
    if profile is None:
        return JSONResponse(status_code=404, content={"detail": "no reference profile loaded"})
    return profile


@app.get("/monitor/ui", response_class=HTMLResponse)
@app.get("/api/monitor/ui", response_class=HTMLResponse)
def monitor_ui() -> str:
    return MONITOR_HTML


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Dehradun Metro Crowd Prediction · MP290</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;600&display=swap" rel="stylesheet">
  <style>
    :root {
      --bg: #0b111a;
      --card: #151d2a;
      --card-border: #233147;
      --text: #e2e8f0;
      --muted: #94a3b8;
      --accent: #38bdf8;
      --accent-hover: #0ea5e9;
      --red-line: #ef4444;
      --blue-line: #3b82f6;
      --yellow-line: #eab308;
      --success: #10b981;
      --warning: #f59e0b;
      --danger: #ef4444;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body {
      font-family: 'Inter', -apple-system, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
      padding: 24px;
    }
    .container { max-width: 1200px; margin: 0 auto; }
    header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      padding-bottom: 20px;
      border-bottom: 1px solid var(--card-border);
      margin-bottom: 24px;
      flex-wrap: wrap;
      gap: 16px;
    }
    .brand h1 { font-size: 24px; font-weight: 800; color: #fff; letter-spacing: -0.5px; }
    .brand p { font-size: 14px; color: var(--muted); margin-top: 2px; }
    .status-pill {
      display: inline-flex;
      align-items: center;
      gap: 8px;
      background: rgba(16, 185, 129, 0.15);
      border: 1px solid rgba(16, 185, 129, 0.3);
      padding: 6px 14px;
      border-radius: 999px;
      font-size: 13px;
      font-weight: 600;
      color: #34d399;
    }
    .status-dot { width: 8px; height: 8px; background: #34d399; border-radius: 50%; box-shadow: 0 0 8px #34d399; }
    .docs-btn {
      text-decoration: none;
      color: var(--text);
      background: var(--card);
      border: 1px solid var(--card-border);
      padding: 7px 14px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 600;
      transition: all 0.2s;
    }
    .docs-btn:hover { background: #1e293b; border-color: var(--accent); }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }
    @media (max-width: 900px) { .grid { grid-template-columns: 1fr; } }
    .card {
      background: var(--card);
      border: 1px solid var(--card-border);
      border-radius: 14px;
      padding: 24px;
    }
    .card h2 { font-size: 18px; font-weight: 700; margin-bottom: 16px; color: #fff; }
    .presets {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      margin-bottom: 20px;
    }
    .preset-btn {
      background: #1e293b;
      border: 1px solid #334155;
      color: #cbd5e1;
      padding: 6px 12px;
      border-radius: 6px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all 0.2s;
    }
    .preset-btn:hover { background: #334155; color: #fff; }
    .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    @media (max-width: 600px) { .form-grid { grid-template-columns: 1fr; } }
    .form-group { display: flex; flex-direction: column; gap: 6px; }
    .form-group.full { grid-column: 1 / -1; }
    label { font-size: 13px; font-weight: 600; color: #cbd5e1; }
    label span.hint { font-size: 11px; font-weight: 400; color: var(--muted); }
    input, select {
      background: #0f172a;
      border: 1px solid #334155;
      color: #fff;
      padding: 10px 12px;
      border-radius: 8px;
      font-size: 14px;
      font-family: inherit;
      outline: none;
      transition: border-color 0.2s;
    }
    input:focus, select:focus { border-color: var(--accent); }
    .submit-btn {
      width: 100%;
      background: var(--accent);
      color: #0b111a;
      border: none;
      padding: 13px 20px;
      border-radius: 10px;
      font-size: 15px;
      font-weight: 700;
      cursor: pointer;
      margin-top: 20px;
      transition: background 0.2s;
    }
    .submit-btn:hover { background: var(--accent-hover); }
    .result-display {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      text-align: center;
      min-height: 240px;
      border-radius: 12px;
      background: #0f172a;
      border: 1px dashed #334155;
      padding: 24px;
      margin-bottom: 20px;
    }
    .result-num {
      font-size: 48px;
      font-weight: 800;
      font-family: 'JetBrains Mono', monospace;
      color: #38bdf8;
      letter-spacing: -1px;
    }
    .result-unit { font-size: 14px; color: var(--muted); font-weight: 500; margin-bottom: 12px; }
    .gate-action {
      display: inline-block;
      padding: 8px 16px;
      border-radius: 8px;
      font-size: 13px;
      font-weight: 700;
      margin-top: 8px;
    }
    .gate-normal { background: rgba(16, 185, 129, 0.2); color: #34d399; border: 1px solid rgba(16, 185, 129, 0.4); }
    .gate-warning { background: rgba(245, 158, 11, 0.2); color: #fbbf24; border: 1px solid rgba(245, 158, 11, 0.4); }
    .gate-danger { background: rgba(239, 68, 68, 0.2); color: #f87171; border: 1px solid rgba(239, 68, 68, 0.4); }
    .error-box {
      width: 100%;
      background: rgba(239, 68, 68, 0.15);
      border: 1px solid rgba(239, 68, 68, 0.3);
      color: #fca5a5;
      padding: 12px;
      border-radius: 8px;
      font-size: 13px;
      text-align: left;
      margin-top: 10px;
    }
    .stats-row {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
      margin-top: 20px;
    }
    .stat-tile {
      background: #0f172a;
      border: 1px solid #1e293b;
      padding: 12px;
      border-radius: 8px;
      text-align: center;
    }
    .stat-val { font-size: 16px; font-weight: 700; color: #fff; font-family: 'JetBrains Mono', monospace; }
    .stat-label { font-size: 11px; color: var(--muted); margin-top: 2px; }
    .footer-info {
      margin-top: 32px;
      padding-top: 20px;
      border-top: 1px solid var(--card-border);
      display: flex;
      justify-content: space-between;
      color: var(--muted);
      font-size: 12px;
      flex-wrap: wrap;
      gap: 12px;
    }
  </style>
</head>
<body>
<div class="container">
  <header>
    <div class="brand">
      <h1>Dehradun Metro Station Crowd Prediction</h1>
      <p>SCSE3040 MLOps Mini Project · Group G134 · Problem MP290</p>
    </div>
    <div style="display:flex; gap:12px; align-items:center;">
      <div class="status-pill"><div class="status-dot"></div><span id="champLabel">Model: @champion</span></div>
      <a href="/monitor/ui" class="docs-btn">Monitoring</a>
      <a href="/docs" target="_blank" class="docs-btn">Swagger Docs ↗</a>
    </div>
  </header>

  <div class="grid">
    <!-- Form Card -->
    <div class="card">
      <h2>Station & Environmental Inputs</h2>
      <div class="presets">
        <span style="font-size:12px; color:var(--muted); align-self:center;">Presets:</span>
        <button type="button" class="preset-btn" onclick="setPreset('rush_yellow')">Yellow Rush</button>
        <button type="button" class="preset-btn" onclick="setPreset('rain_red')">Red Rain</button>
        <button type="button" class="preset-btn" onclick="setPreset('weekend_blue')">Blue Weekend</button>
        <button type="button" class="preset-btn" style="border-color:#ef4444; color:#fca5a5" onclick="setPreset('rule1_bad')">Rule 1 Error</button>
        <button type="button" class="preset-btn" style="border-color:#ef4444; color:#fca5a5" onclick="setPreset('rule2_bad')">Rule 2 Error</button>
      </div>

      <form id="predictForm" onsubmit="handlePredict(event)">
        <div class="form-grid">
          <div class="form-group">
            <label for="line">Metro Line</label>
            <select id="line" name="line" required>
              <option value="Yellow Line" selected>Yellow Line</option>
              <option value="Red Line">Red Line</option>
              <option value="Blue Line">Blue Line</option>
            </select>
          </div>
          <div class="form-group">
            <label for="day_type">Day Type</label>
            <select id="day_type" name="day_type" required>
              <option value="weekday" selected>Weekday</option>
              <option value="weekend">Weekend</option>
              <option value="holiday">Holiday</option>
            </select>
          </div>
          <div class="form-group">
            <label for="hour">Hour of the Day <span class="hint">(0 - 23)</span></label>
            <input type="number" id="hour" name="hour" min="0" max="23" value="18" required>
          </div>
          <div class="form-group">
            <label for="nearby_offices">Nearby Offices <span class="hint">(Max 150)</span></label>
            <input type="number" id="nearby_offices" name="nearby_offices" value="90" required>
          </div>
          <div class="form-group">
            <label for="temp_c">Temperature <span class="hint">(°C)</span></label>
            <input type="number" step="0.1" id="temp_c" name="temp_c" value="30.5" required>
          </div>
          <div class="form-group">
            <label for="rain_mm">Rainfall <span class="hint">(last hour, mm)</span></label>
            <input type="number" step="0.1" min="0" id="rain_mm" name="rain_mm" value="2.0" required>
          </div>
          <div class="form-group">
            <label for="feeder_buses">Feeder Buses Arriving</label>
            <input type="number" min="0" id="feeder_buses" name="feeder_buses" value="20" required>
          </div>
          <div class="form-group">
            <label for="ticket_price_rs">Avg Fare <span class="hint">(Rs, Min 5)</span></label>
            <input type="number" step="0.5" id="ticket_price_rs" name="ticket_price_rs" value="35" required>
          </div>
        </div>
        <button type="submit" class="submit-btn" id="subBtn">Predict Metro Station Crowd</button>
      </form>
    </div>

    <!-- Output Card -->
    <div class="card">
      <h2>Prediction & Gate Recommendation</h2>
      <div class="result-display" id="resBox">
        <div id="initPrompt" style="color:var(--muted); font-size:14px;">Select parameters and click Predict</div>
        <div id="loading" style="display:none; color:var(--accent);">Computing prediction with champion model...</div>
        <div id="resContent" style="display:none;">
          <div class="result-num" id="predVal">0</div>
          <div class="result-unit">predicted entries in the next hour</div>
          <div id="gateBadge" class="gate-action">Standard Operation</div>
        </div>
        <div id="errContent" class="error-box" style="display:none;"></div>
      </div>

      <div class="stats-row">
        <div class="stat-tile">
          <div class="stat-val" id="statValV1" style="color:#38bdf8;">-</div>
          <div class="stat-label">v1 MAE (check set)</div>
        </div>
        <div class="stat-tile">
          <div class="stat-val" id="statValV2" style="color:#34d399;">-</div>
          <div class="stat-label">v2 MAE (check set)</div>
        </div>
        <div class="stat-tile">
          <div class="stat-val" id="statValRed" style="color:#f59e0b;">-</div>
          <div class="stat-label">Error Change</div>
        </div>
      </div>

      <div style="margin-top:20px; font-size:12px; color:var(--muted); line-height:1.6;">
        <strong>Client Validation Rules:</strong><br>
        • Rule 1: <code>nearby_offices &le; 150</code> (office density ceiling)<br>
        • Rule 2: <code>ticket_price_rs &ge; 5</code> (fare typing mistake prevention)<br>
        Enforced strictly in Pydantic schema; violations return HTTP 422 before model execution.
      </div>
    </div>
  </div>

  <div class="footer-info">
    <div>Group G134: S24CSEU1284 (Pranjal) · S24CSEU1277 (Anshul) · S24CSEU0505 (Shivam) · S24CSEU1283 (Prabhjot) · S24CSEU0095 (Udbhav)</div>
    <div>Batch 18 · Faculty: Dr. Ravi Pratap</div>
  </div>
</div>

<script>
const PRESETS = {
  rush_yellow: { line: 'Yellow Line', day_type: 'weekday', hour: 18, nearby_offices: 95, temp_c: 31, rain_mm: 1.5, feeder_buses: 25, ticket_price_rs: 35 },
  rain_red: { line: 'Red Line', day_type: 'weekday', hour: 19, nearby_offices: 70, temp_c: 24, rain_mm: 45.0, feeder_buses: 15, ticket_price_rs: 30 },
  weekend_blue: { line: 'Blue Line', day_type: 'weekend', hour: 14, nearby_offices: 40, temp_c: 28, rain_mm: 0.0, feeder_buses: 10, ticket_price_rs: 40 },
  rule1_bad: { line: 'Yellow Line', day_type: 'weekday', hour: 18, nearby_offices: 155, temp_c: 30, rain_mm: 0, feeder_buses: 20, ticket_price_rs: 35 },
  rule2_bad: { line: 'Yellow Line', day_type: 'weekday', hour: 18, nearby_offices: 80, temp_c: 30, rain_mm: 0, feeder_buses: 20, ticket_price_rs: 3.5 }
};

function setPreset(name) {
  const p = PRESETS[name];
  if (!p) return;
  for (const k in p) {
    const el = document.getElementById(k);
    if (el) el.value = p[k];
  }
  handlePredict(new Event('submit'));
}

async function handlePredict(e) {
  if (e) e.preventDefault();
  const form = document.getElementById('predictForm');
  const initPrompt = document.getElementById('initPrompt');
  const loading = document.getElementById('loading');
  const resContent = document.getElementById('resContent');
  const errContent = document.getElementById('errContent');
  const predVal = document.getElementById('predVal');
  const gateBadge = document.getElementById('gateBadge');

  initPrompt.style.display = 'none';
  resContent.style.display = 'none';
  errContent.style.display = 'none';
  loading.style.display = 'block';

  const payload = {
    hour: parseInt(document.getElementById('hour').value),
    nearby_offices: parseInt(document.getElementById('nearby_offices').value),
    temp_c: parseFloat(document.getElementById('temp_c').value),
    rain_mm: parseFloat(document.getElementById('rain_mm').value),
    feeder_buses: parseInt(document.getElementById('feeder_buses').value),
    ticket_price_rs: parseFloat(document.getElementById('ticket_price_rs').value),
    day_type: document.getElementById('day_type').value,
    line: document.getElementById('line').value
  };

  try {
    const res = await fetch('/predict', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });

    loading.style.display = 'none';

    if (res.ok) {
      const data = await res.json();
      predVal.textContent = Math.round(data.entries_per_hour).toLocaleString();
      
      const val = data.entries_per_hour;
      if (val < 3000) {
        gateBadge.className = 'gate-action gate-normal';
        gateBadge.textContent = 'Normal Crowd · 3 Standard Turnstiles Active';
      } else if (val < 5000) {
        gateBadge.className = 'gate-action gate-warning';
        gateBadge.textContent = 'Moderate Rush · Open 2 Additional Gates';
      } else {
        gateBadge.className = 'gate-action gate-danger';
        gateBadge.textContent = 'Congestion Alert · Open All Gates + Alert Staff';
      }
      resContent.style.display = 'block';
    } else {
      const err = await res.json();
      const msg = err.detail && err.detail[0] ? err.detail[0].msg : JSON.stringify(err);
      errContent.textContent = 'HTTP 422 Client Rule Rejection: ' + msg;
      errContent.style.display = 'block';
    }
  } catch (err) {
    loading.style.display = 'none';
    errContent.textContent = 'Connection error: ' + err.message;
    errContent.style.display = 'block';
  }
}

// Fetch dynamic performance stats from API
(async function loadStats() {
  try {
    const res = await fetch('/stats');
    if (res.ok) {
      const s = await res.json();
      if (s.v1_check_mae != null) document.getElementById('statValV1').textContent = s.v1_check_mae.toFixed(2);
      if (s.v2_check_mae != null) document.getElementById('statValV2').textContent = s.v2_check_mae.toFixed(2);
      if (s.reduction_pct != null) document.getElementById('statValRed').textContent = (s.reduction_pct > 0 ? '+' : '') + s.reduction_pct.toFixed(1) + '%';
      if (s.champion_version != null) document.getElementById('champLabel').textContent = 'Model: @champion (v' + s.champion_version + ')';
    }
  } catch (e) {
    // /stats unavailable: tiles stay at "-" rather than showing invented numbers
  }
})();
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    """Frontend web interface for station crowd prediction and gate management."""
    return DASHBOARD_HTML



MONITOR_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Live Monitoring · MP290</title>
  <style>
    :root { --bg:#0b111a; --card:#151d2a; --line:#233147; --text:#e2e8f0; --muted:#94a3b8;
            --accent:#38bdf8; --ok:#34d399; --warn:#fbbf24; --bad:#f87171; }
    * { box-sizing:border-box; margin:0; padding:0; }
    body { font-family:Inter,-apple-system,Segoe UI,sans-serif; background:var(--bg); color:var(--text);
           padding:24px; line-height:1.5; }
    .wrap { max-width:1200px; margin:0 auto; }
    header { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px;
             border-bottom:1px solid var(--line); padding-bottom:16px; margin-bottom:20px; }
    h1 { font-size:22px; } h2 { font-size:16px; margin-bottom:12px; }
    .sub { color:var(--muted); font-size:13px; }
    a.btn, button { background:var(--card); color:var(--text); border:1px solid var(--line);
                    padding:7px 14px; border-radius:8px; font-size:13px; font-weight:600;
                    text-decoration:none; cursor:pointer; }
    button:hover, a.btn:hover { border-color:var(--accent); }
    .pill { padding:6px 14px; border-radius:999px; font-weight:700; font-size:13px; border:1px solid; }
    .ok { color:var(--ok); border-color:var(--ok); } .drift { color:var(--bad); border-color:var(--bad); }
    .collecting, .no_reference { color:var(--warn); border-color:var(--warn); }
    .tiles { display:grid; grid-template-columns:repeat(4,1fr); gap:12px; margin-bottom:20px; }
    .tile, .card { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }
    .tile .v { font-size:22px; font-weight:800; font-variant-numeric:tabular-nums; }
    .tile .l { font-size:12px; color:var(--muted); }
    .grid { display:grid; grid-template-columns:1fr 1fr; gap:20px; margin-bottom:20px; }
    @media (max-width:900px) { .grid, .tiles { grid-template-columns:1fr 1fr; } }
    table { width:100%; border-collapse:collapse; font-size:13px; }
    th, td { text-align:left; padding:7px 6px; border-bottom:1px solid var(--line); }
    th { color:var(--muted); font-weight:600; }
    td.num { font-variant-numeric:tabular-nums; }
    .bar { height:8px; border-radius:4px; background:#0f172a; overflow:hidden; min-width:80px; }
    .bar > span { display:block; height:100%; }
    .note { color:var(--muted); font-size:12px; margin-top:10px; }
    .demo { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
  </style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Live Monitoring · Dehradun Metro Crowd</h1>
      <div class="sub">Recent requests compared with the training data (PSI, 10 bins). Refreshes every 5 s.</div>
    </div>
    <div style="display:flex; gap:10px; align-items:center;">
      <span id="status" class="pill collecting">loading…</span>
      <a class="btn" href="/">Predictor</a>
      <a class="btn" href="/monitor" target="_blank">JSON</a>
    </div>
  </header>

  <div class="tiles">
    <div class="tile"><div class="v" id="samples">-</div><div class="l">rows in window</div></div>
    <div class="tile"><div class="v" id="seen">-</div><div class="l">rows seen since start</div></div>
    <div class="tile"><div class="v" id="rejected">-</div><div class="l">rejected requests (422)</div></div>
    <div class="tile"><div class="v" id="latency">-</div><div class="l">average latency (ms)</div></div>
  </div>

  <div class="grid">
    <div class="card">
      <h2>Feature drift (PSI)</h2>
      <table><thead><tr><th>feature</th><th>PSI</th><th></th><th>reading</th></tr></thead>
        <tbody id="psiRows"></tbody></table>
      <div class="note" id="psiNote"></div>
    </div>
    <div class="card">
      <h2>Traffic by line</h2>
      <table><thead><tr><th>line</th><th>live share</th><th>training share</th><th>rows</th><th>mean prediction</th></tr></thead>
        <tbody id="lineRows"></tbody></table>
      <div class="note">Model: <span id="model">-</span></div>
    </div>
  </div>

  <div class="card">
    <h2>Demo traffic</h2>
    <div class="demo">
      <button id="normalBtn" type="button">Send 300 normal requests</button>
      <button id="driftBtn" type="button">Send 300 drifted requests (nearby_offices +45)</button>
      <span class="sub" id="demoMsg"></span>
    </div>
    <div class="note">Demo rows are drawn from the training distribution (or shifted like the July-August data) and
      sent to <code>/predict/batch</code>. They are real requests: they count in the metrics and the window.</div>
  </div>
</div>

<script>
const LABEL = v => v > 0.25 ? "big shift" : v > 0.1 ? "moderate" : "stable";
const COLOR = v => v > 0.25 ? "var(--bad)" : v > 0.1 ? "var(--warn)" : "var(--ok)";
const STATUS_TEXT = { ok: "No drift", drift: "DRIFT", collecting: "Collecting data", no_reference: "No reference" };
let reference = null;

function cell(row, text, cls) {
  const td = document.createElement("td"); td.textContent = text;
  if (cls) td.className = cls; row.appendChild(td); return td;
}

async function refresh() {
  try {
    const [m, s] = await Promise.all([fetch("/monitor").then(r => r.json()),
                                      fetch("/metrics").then(r => r.json())]);
    const st = document.getElementById("status");
    st.textContent = STATUS_TEXT[m.status] || m.status;
    st.className = "pill " + m.status;
    document.getElementById("samples").textContent = m.samples + " / " + m.window_size;
    document.getElementById("seen").textContent = m.total_seen;
    document.getElementById("rejected").textContent = s.rejected_total;
    document.getElementById("latency").textContent = s.avg_latency_ms ?? "-";
    document.getElementById("model").textContent =
      m.model_version + (m.registry_version ? " (registry version " + m.registry_version + ")" : "");

    const body = document.getElementById("psiRows"); body.replaceChildren();
    const cols = Object.keys((reference || {}).columns || m.psi);
    for (const c of cols) {
      const v = m.psi[c]; const tr = document.createElement("tr");
      cell(tr, c);
      cell(tr, v == null ? "-" : v.toFixed(4), "num");
      const td = document.createElement("td"); const bar = document.createElement("div"); bar.className = "bar";
      const fill = document.createElement("span");
      fill.style.width = v == null ? "0%" : Math.min(100, v / 0.5 * 100) + "%";
      fill.style.background = v == null ? "transparent" : COLOR(v);
      bar.appendChild(fill); td.appendChild(bar); tr.appendChild(td);
      cell(tr, v == null ? "-" : LABEL(v) + (m.drifted.includes(c) ? "  ⚠" : ""));
      body.appendChild(tr);
    }
    document.getElementById("psiNote").textContent = m.status === "no_reference"
      ? "No reference profile loaded (reports/reference_profile.json)."
      : m.samples < m.min_samples
        ? "PSI needs at least " + m.min_samples + " rows in the window (" + m.samples + " so far)."
        : "Alert above PSI " + m.threshold + ". Bar is full at PSI 0.5.";

    const lines = document.getElementById("lineRows"); lines.replaceChildren();
    const names = new Set([...Object.keys(m.reference_group_share), ...Object.keys(m.group_share)]);
    for (const n of [...names].sort()) {
      const tr = document.createElement("tr"); const g = m.predictions.by_group[n] || {};
      cell(tr, n);
      cell(tr, m.group_share[n] != null ? (m.group_share[n] * 100).toFixed(1) + "%" : "-", "num");
      cell(tr, m.reference_group_share[n] != null ? (m.reference_group_share[n] * 100).toFixed(1) + "%" : "-", "num");
      cell(tr, g.count ?? 0, "num");
      cell(tr, g.mean != null ? Math.round(g.mean).toLocaleString() : "-", "num");
      lines.appendChild(tr);
    }
  } catch (e) {
    document.getElementById("status").textContent = "unreachable";
  }
}

function pick(weights) {
  let r = Math.random() * weights.reduce((a, b) => a + b, 0);
  for (let i = 0; i < weights.length; i++) { r -= weights[i]; if (r <= 0) return i; }
  return weights.length - 1;
}

function sample(col) {
  const p = reference.columns[col]; const i = pick(p.expected);
  const lo = i === 0 ? p.min : p.edges[i - 1];
  const hi = i === p.expected.length - 1 ? p.max : p.edges[i];
  return lo + Math.random() * (hi - lo);
}

async function sendDemo(shift) {
  const msg = document.getElementById("demoMsg");
  if (!reference) { msg.textContent = "No reference profile, so no demo traffic."; return; }
  const lines = Object.keys(reference.group_share);
  const shares = lines.map(l => reference.group_share[l]);
  const days = ["weekday", "weekend", "holiday"];
  const items = [];
  for (let k = 0; k < 300; k++) {
    items.push({
      hour: Math.min(23, Math.max(0, Math.round(sample("hour")))),
      nearby_offices: Math.min(150, Math.round(sample("nearby_offices")) + shift),
      temp_c: +sample("temp_c").toFixed(1),
      rain_mm: Math.max(0, +sample("rain_mm").toFixed(1)),
      feeder_buses: Math.max(0, Math.round(sample("feeder_buses"))),
      ticket_price_rs: Math.max(5, Math.round(sample("ticket_price_rs"))),
      day_type: days[Math.floor(Math.random() * 3)],
      line: lines[pick(shares)]
    });
  }
  msg.textContent = "sending…";
  const r = await fetch("/predict/batch", { method: "POST", headers: { "Content-Type": "application/json" },
                                            body: JSON.stringify({ items }) });
  msg.textContent = r.ok ? "sent 300 " + (shift ? "drifted" : "normal") + " requests" : "failed: HTTP " + r.status;
  refresh();
}

document.getElementById("normalBtn").onclick = () => sendDemo(0);
document.getElementById("driftBtn").onclick = () => sendDemo(45);
fetch("/monitor/reference").then(r => r.ok ? r.json() : null).then(p => { reference = p; refresh(); });
setInterval(refresh, 5000);
</script>
</body>
</html>
"""
