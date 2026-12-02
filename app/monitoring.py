"""
Live drift monitoring for the prediction service.

Every request that reaches the model is added to a rolling window (the last
MONITOR_WINDOW feature rows, default 1000). GET /monitor compares that window
with the training data's reference profile (reports/reference_profile.json),
using the same PSI as the training pipeline, and reports which features have
moved.

PSI is noisy on small samples: with no drift at all it averages about 0.22 on
50 rows (close to the 0.25 alert), 0.05 on 200 and 0.01 on 1000. So no drift
verdict is given until the window holds at least MONITOR_MIN_SAMPLES rows
(default 200).

This module only needs numpy, so it runs wherever the API runs (Docker, Vercel)
without the training package. tests/test_api.py checks that its PSI equals
mp290.monitor.psi_from_profile.

The window lives in memory: it is per process and empties on restart (on
Vercel, per serverless instance). Only feature values and predictions are
kept, never anything about the person sending the request.
"""

import json
import threading
from collections import deque
from pathlib import Path

import numpy as np

EPS = 1e-4
DEFAULT_THRESHOLD = 0.25


def live_psi(col_profile: dict, values) -> float:
    edges = np.array([-np.inf, *col_profile["edges"], np.inf])
    actual = np.histogram(np.asarray(values, dtype=float), edges)[0] / len(values)
    expected = np.clip(np.asarray(col_profile["expected"]), EPS, None)
    actual = np.clip(actual, EPS, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def load_profile(candidates: list[Path]) -> dict | None:
    """The first readable reference profile among the candidate paths, or None."""
    for path in candidates:
        try:
            if path.exists():
                with open(path, encoding="utf-8") as f:
                    profile = json.load(f)
                if profile.get("columns"):
                    return profile
        except (OSError, ValueError):
            continue
    return None


class LiveMonitor:
    def __init__(self, profile: dict | None, window: int = 1000, min_samples: int = 200):
        self.profile = profile
        self.window = window
        self.min_samples = min_samples
        self.threshold = (profile or {}).get("psi_alert_threshold", DEFAULT_THRESHOLD)
        self.group_col = (profile or {}).get("group_column", "line")
        self._rows: deque = deque(maxlen=window)
        self._lock = threading.Lock()
        self.total_seen = 0

    def record(self, rows: list[dict], predictions: list[float]) -> None:
        with self._lock:
            for row, pred in zip(rows, predictions):
                self._rows.append({**row, "_prediction": float(pred)})
            self.total_seen += len(rows)

    def reset(self) -> None:
        with self._lock:
            self._rows.clear()
            self.total_seen = 0

    def snapshot(self) -> dict:
        with self._lock:
            rows = list(self._rows)
            total = self.total_seen
        out = {"window_size": self.window, "samples": len(rows), "total_seen": total,
               "min_samples": self.min_samples, "threshold": self.threshold,
               "reference_available": self.profile is not None,
               "psi": {}, "drifted": [], "status": "collecting",
               "group_share": {}, "reference_group_share": (self.profile or {}).get("group_share", {}),
               "predictions": self._prediction_summary(rows)}
        if rows:
            groups = [r.get(self.group_col) for r in rows]
            values, counts = np.unique(np.array(groups, dtype=str), return_counts=True)
            out["group_share"] = {v: round(c / len(rows), 4) for v, c in zip(values, counts)}
        if self.profile is None:
            out["status"] = "no_reference"
            return out
        if len(rows) < self.min_samples:
            return out
        for col, col_profile in self.profile["columns"].items():
            values = [r[col] for r in rows if col in r]
            if len(values) >= self.min_samples:
                out["psi"][col] = round(live_psi(col_profile, values), 4)
        out["drifted"] = sorted((c for c, v in out["psi"].items() if v > self.threshold),
                                key=lambda c: out["psi"][c], reverse=True)
        out["status"] = "drift" if out["drifted"] else "ok"
        return out

    def _prediction_summary(self, rows: list[dict]) -> dict:
        if not rows:
            return {"count": 0, "mean": None, "by_group": {}}
        preds = np.array([r["_prediction"] for r in rows])
        by_group: dict = {}
        for r in rows:
            g = by_group.setdefault(str(r.get(self.group_col)), [])
            g.append(r["_prediction"])
        return {"count": len(rows), "mean": round(float(preds.mean()), 1),
                "by_group": {g: {"count": len(v), "mean": round(float(np.mean(v)), 1)}
                             for g, v in sorted(by_group.items())}}
