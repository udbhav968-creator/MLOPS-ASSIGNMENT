"""
Builds the group's documents from the project's REAL outputs (nothing typed by hand):

    docs/G134_MP290_Project_Report.docx / .html   - what was built, with the numbers
    docs/G134_Member_Tasks.docx / .html            - what each member must do to submit

Every number comes from reports/findings.yaml, mlflow.db, params.yaml, the k8s / CI
files, predictions/holdout_predictions.csv, the raw CSVs (if present) and live runs
of pytest and the self-check. Re-run after the pipeline changes:

    python docs/build_docs.py            (needs python-docx, matplotlib, pandas, PyYAML)

Set PROJECT_PY to the interpreter that has the project installed (default "py -3.12"
on Windows, the current interpreter elsewhere) so pytest / selfcheck can be run.
"""

import base64
import html
import os
import re
import shutil
import sqlite3
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import docx
import matplotlib.pyplot as plt
import pandas as pd
import yaml
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from matplotlib.patches import FancyBboxPatch

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
FIG = DOCS / "figures"
sys.path.insert(0, str(ROOT / "src"))

REPO_URL = "https://github.com/udbhav968-creator/MLOPS-ASSIGNMENT"
LIVE_URL = "https://mlops-assignment-nu.vercel.app"
FORM_URL = "https://forms.cloud.microsoft/r/9ZPB1ZzcAK"
DEADLINE = "Sun 29 Nov 2026, 11:59 PM"

MEMBERS = [  # from GROUP.md in the problem zip; roles from docs/TEAM_PLAN.md
    {"id": "S24CSEU1284", "name": "Pranjal Bisht", "slot": "M1", "role": "Data lead",
     "files": ["data/raw/*.dvc", "params.yaml", "src/mp290/config.py", "src/mp290/profiling.py",
               "src/mp290/cleaning.py", "tests/test_data_checks.py"]},
    {"id": "S24CSEU1277", "name": "Anshul Kundu", "slot": "M2", "role": "Model lead",
     "files": ["src/mp290/model.py", "src/mp290/train.py", "pyproject.toml"]},
    {"id": "S24CSEU0505", "name": "Shivam Singh Anand", "slot": "M3", "role": "Service lead",
     "files": ["app/main.py", "tests/test_api.py", "Dockerfile", ".dockerignore"]},
    {"id": "S24CSEU1283", "name": "Prabhjot Singh", "slot": "M4", "role": "Ops lead",
     "files": [".github/workflows/ci.yml", "k8s/deployment.yaml", "k8s/service.yaml",
               "src/mp290/selfcheck.py", "vercel.json", "api/index.py"]},
    {"id": "S24CSEU0095", "name": "Udbhav", "slot": "M5", "role": "Monitoring lead (repo owner)",
     "files": ["src/mp290/monitor.py", "src/mp290/retrain.py", "src/mp290/pipeline.py",
               "tests/test_monitoring.py", "reports/findings.yaml"]},
]


# ======================================================================
# 1. Facts: read everything from the project's own outputs
# ======================================================================
def run(cmd: list[str]) -> str:
    try:
        env = {**os.environ, "PYTHONPATH": "src"}
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=900, env=env)
        return p.stdout + p.stderr
    except Exception as err:
        return f"could not run {cmd}: {err}"


def gather() -> dict:
    f = {}
    params = yaml.safe_load((ROOT / "params.yaml").read_text(encoding="utf-8"))
    fnd = yaml.safe_load((ROOT / "reports/findings.yaml").read_text(encoding="utf-8"))
    f["params"], f["findings"] = params, fnd
    mon, trk = fnd["monitoring"], fnd["tracking"]

    # ---- MLflow (mlflow.db) ----
    con = sqlite3.connect(ROOT / "mlflow.db")
    runs = con.execute("select run_uuid, name, start_time from runs "
                       "where lifecycle_stage='active'").fetchall()
    latest = {}
    for rid, name, st in runs:
        if name not in latest or st > latest[name][1]:
            latest[name] = (rid, st)

    def metric(rid, key):
        r = con.execute("select value from metrics where run_uuid=? and key=? "
                        "order by timestamp desc limit 1", (rid, key)).fetchone()
        return r[0] if r else None

    def param(rid, key):
        r = con.execute("select value from params where run_uuid=? and key=?", (rid, key)).fetchone()
        return r[0] if r else None

    f["n_runs"] = len(runs)
    f["candidates"] = [(c["name"], metric(latest[f"v1_{c['name']}"][0], "mae_val"))
                       for c in params["train"]["candidates"] if f"v1_{c['name']}" in latest]
    f["best_name"], f["best_mae"] = min(f["candidates"], key=lambda x: x[1])
    f["weights"] = [(w, metric(latest[f"v2_select_weight_{w}"][0], "mae_inner_val"))
                    for w in params["retrain"]["recent_weights"]
                    if f"v2_select_weight_{w}" in latest]
    v2 = latest.get("v2_retrained", (None,))[0]
    f["chosen_weight"] = param(v2, "recent_weight") if v2 else None
    f["check_rows"] = param(v2, "check_rows") if v2 else None
    f["first_rows"] = param(v2, "later_first_rows") if v2 else None
    f["data_sha256"] = param(trk["best_run_id"], "data_sha256")
    f["versions"] = [r[0] for r in con.execute(
        "select version from model_versions where name=?", (trk["registered_model_name"],))]
    con.close()

    # ---- monitoring / decision (findings.yaml) ----
    f["psi"], f["mae_by_group"] = mon["psi"], mon["mae_by_group"]
    f["most_drifted"], f["worst_group"] = mon["most_drifted_feature"], mon["worst_served_group"]
    f["v1_check"], f["v2_check"] = mon["mae_v1_on_check"], mon["mae_v2_on_check"]
    f["decision"], f["champion"] = mon["decision"], trk["champion_version"]
    f["promo_bar"] = round((1 - params["retrain"]["promotion_min_improvement"]) * f["v1_check"], 2)
    f["change_pct"] = round((f["v2_check"] - f["v1_check"]) / f["v1_check"] * 100, 1)
    f["issues"] = fnd["data_issues"]

    # ---- raw data details (only if the CSVs are on this machine) ----
    f["has_data"] = (ROOT / params["data"]["train"]).exists()
    if f["has_data"]:
        from mp290.cleaning import clean_train
        from mp290.profiling import TARGET, longest_stuck_run_days, target_typo_mask
        raw = pd.read_csv(ROOT / params["data"]["train"])
        later = pd.read_csv(ROOT / params["data"]["later"])
        hold_cols = list(pd.read_csv(ROOT / params["data"]["holdout"], nrows=1).columns)
        clean = clean_train(raw, hold_cols)
        mask = target_typo_mask(raw)
        f["raw_rows"], f["clean_rows"], f["later_rows"] = len(raw), len(clean), len(later)
        f["rain_means"] = raw.groupby("line")["rain_mm"].mean().round(1).to_dict()
        f["typo_gap"] = (int(raw.loc[~mask, TARGET].max()), int(raw.loc[mask, TARGET].min()))
        f["stuck_days"] = longest_stuck_run_days(raw)
        f["offices_train"] = (int(clean.nearby_offices.min()), int(clean.nearby_offices.max()))
        f["offices_later"] = (int(later.nearby_offices.min()), int(later.nearby_offices.max()))

    # ---- predictions ----
    pred = pd.read_csv(ROOT / params["outputs"]["predictions"])
    f["pred_n"] = len(pred)
    f["pred_stats"] = (pred.prediction.min(), pred.prediction.mean(), pred.prediction.max())

    # ---- deployment files ----
    dep = yaml.safe_load((ROOT / "k8s/deployment.yaml").read_text(encoding="utf-8"))
    svc = yaml.safe_load((ROOT / "k8s/service.yaml").read_text(encoding="utf-8"))
    c = dep["spec"]["template"]["spec"]["containers"][0]
    f["k8s"] = {"name": dep["metadata"]["name"], "replicas": dep["spec"]["replicas"],
                "image": c["image"], "port": c["ports"][0]["containerPort"],
                "ready": c["readinessProbe"]["initialDelaySeconds"],
                "live": c["livenessProbe"]["initialDelaySeconds"],
                "svc": svc["metadata"]["name"], "svc_port": svc["spec"]["ports"][0]["port"],
                "target": svc["spec"]["ports"][0]["targetPort"], "type": svc["spec"].get("type")}
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    f["docker_base"] = re.search(r"^FROM\s+(\S+)", dockerfile, re.MULTILINE).group(1)
    ci = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8"))
    job = next(iter(ci["jobs"].values()))
    f["ci_runner"] = job["runs-on"]
    f["ci_python"] = next((s["with"]["python-version"] for s in job["steps"]
                           if "setup-python" in s.get("uses", "")), "?")

    # ---- live verification ----
    py = os.environ.get("PROJECT_PY", "py -3.12" if os.name == "nt" else sys.executable).split()
    out = run(py + ["-m", "pytest", "-q"])
    m = re.search(r"(\d+) passed", out)
    fail = re.search(r"(\d+) failed", out)
    f["pytest"] = f"{m.group(1)} passed" + (f", {fail.group(1)} failed" if fail else "") if m else "not run"
    out = run(py + ["-m", "mp290.selfcheck"])
    m = re.search(r"(\d+)/(\d+) checks pass", out)
    f["selfcheck"] = f"{m.group(1)}/{m.group(2)} checks pass" if m else "not run"
    f["commit"] = run(["git", "rev-parse", "--short", "HEAD"]).strip()
    f["generated"] = datetime.now().strftime("%d %b %Y, %I:%M %p")
    return f


# ======================================================================
# 2. Figures, drawn from the facts
# ======================================================================
INK, MUTED, BLUE, GREEN, ORANGE, RED = "#0f172a", "#475569", "#0e7490", "#059669", "#d97706", "#dc2626"


def box(ax, x, y, w, h, title, body, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.06",
                                fc="white", ec=color, lw=2.2))
    ax.text(x + w / 2, y + h * 0.72, title, ha="center", va="center", fontsize=10.5,
            weight="bold", color=INK)
    ax.text(x + w / 2, y + h * 0.33, body, ha="center", va="center", fontsize=8.6, color=MUTED,
            linespacing=1.4)


def arrow(ax, x1, y1, x2, y2, color=MUTED, text=None, rad=0.0):
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="-|>", color=color, lw=1.8,
                                connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, text, ha="center", fontsize=8.5,
                color=color, style="italic")


def fig_architecture(f, path):
    fig, ax = plt.subplots(figsize=(13, 6.6))
    ax.set_xlim(0, 13); ax.set_ylim(0, 6.6); ax.axis("off")
    w, h = 2.7, 1.55
    xs = [0.3, 3.5, 6.7, 9.9]
    y_top, y_bot = 4.25, 0.75
    n_present = sum(1 for v in f["issues"].values() if v["present"])
    rows = (f"{f['raw_rows']} -> {f['clean_rows']} rows" if f["has_data"] else "cleaning driven by checks")
    top = [("1. Data + DVC", "train.csv, later.csv\nversioned by md5 (.dvc files)\nCSVs not in git", BLUE),
           ("2. Checks + cleaning", f"7 checks, {n_present} problems present\n{rows}\nleak column dropped", BLUE),
           ("3. v1 training", f"{len(f['candidates'])} candidates, MLflow tracked\nbest: {f['best_name']}\n"
                              f"val MAE {f['best_mae']:.2f}", BLUE),
           ("4. Model registry", f"{len(f['versions'])} registered versions\n@champion = version {f['champion']}\n"
                                 f"{f['n_runs']} runs in mlflow.db", BLUE)]
    k = f["k8s"]
    bottom = [("8. Retraining", f"recency weight x{f['chosen_weight']}\ncheck MAE {f['v1_check']:.0f} -> "
                                f"{f['v2_check']:.0f}\ndecision: {f['decision']}", ORANGE),
              ("7. Monitoring", f"PSI on 6 numeric columns\nmost drifted: {f['most_drifted']}\n"
                                f"worst line: {f['worst_group']}", ORANGE),
              ("6. Ship + run", f"Docker {f['docker_base']}\nCI: pytest on every push\n"
                                f"K8s: {k['replicas']} replicas, probes", GREEN),
              ("5. Serve", "FastAPI POST /predict, GET /health\nclient rules in schema -> 422\n"
                           "JSON logs to stdout", GREEN)]
    for i, (t, b, c) in enumerate(top):
        box(ax, xs[i], y_top, w, h, t, b, c)
        if i < 3:
            arrow(ax, xs[i] + w + 0.03, y_top + h / 2, xs[i + 1] - 0.03, y_top + h / 2)
    for i, (t, b, c) in enumerate(bottom):
        box(ax, xs[i], y_bot, w, h, t, b, c)
        if i < 3:
            arrow(ax, xs[i + 1] - 0.03, y_bot + h / 2, xs[i] + w + 0.03, y_bot + h / 2)
    arrow(ax, xs[3] + w / 2, y_top - 0.03, xs[3] + w / 2, y_bot + h + 0.03)
    ax.text(xs[3] + w / 2 + 0.14, (y_top + y_bot + h) / 2, "champion\nserved",
            va="center", fontsize=8.5, color=MUTED, style="italic")
    # Retraining -> Model registry (clean path through the middle corridor, no box overlap)
    arrow(ax, xs[0] + w / 2, y_bot + h + 0.04, xs[3] + 0.35, y_top - 0.04, color=ORANGE, rad=-0.06)
    ax.text(4.9, 3.62, f"v2 registered; promoted to @champion only if >= "
                       f"{f['params']['retrain']['promotion_min_improvement']:.0%} better",
            ha="center", va="center", fontsize=8.8, color=ORANGE, style="italic",
            bbox=dict(boxstyle="round,pad=0.25", fc="white", ec="none", alpha=0.9))
    ax.set_title("End-to-end MLOps pipeline - G134 / MP290 (values read from the project outputs)",
                 fontsize=13, weight="bold", color=INK)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)


def fig_monitoring(f, path):
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.6))
    psi = f["psi"]
    cols = list(psi)
    vals = [psi[c] for c in cols]
    ax = axes[0]
    ax.barh(cols, vals, color=[RED if v > 0.25 else ORANGE if v > 0.1 else BLUE for v in vals])
    ax.axvline(0.1, ls="--", color=GREEN, lw=1); ax.axvline(0.25, ls="--", color=RED, lw=1)
    for i, v in enumerate(vals):
        ax.text(v + max(vals) * 0.01, i, f"{v:.4f}", va="center", fontsize=9)
    ax.set_title("PSI: cleaned train vs later (10 bins)", weight="bold")
    ax.set_xlabel("PSI  (<0.1 stable, >0.25 big shift)")

    ax = axes[1]
    g = f["mae_by_group"]
    ax.bar(list(g), list(g.values()), color=[RED if k == f["worst_group"] else BLUE for k in g])
    for i, v in enumerate(g.values()):
        ax.text(i, v, f"{v:.1f}", ha="center", va="bottom", fontsize=9)
    ax.set_title("v1 MAE on later.csv, per line", weight="bold"); ax.set_ylabel("MAE (people)")

    ax = axes[2]
    labels = ["v1", f"promotion bar\n({f['params']['retrain']['promotion_min_improvement']:.0%} lower)", "v2"]
    vals = [f["v1_check"], f["promo_bar"], f["v2_check"]]
    ax.bar(labels, vals, color=[RED, "#94a3b8", GREEN])
    for i, v in enumerate(vals):
        ax.text(i, v, f"{v:.2f}", ha="center", va="bottom", fontsize=9)
    ax.set_title(f"Check set (last 30%): {f['change_pct']:+.1f}% -> {f['decision']}", weight="bold")
    ax.set_ylabel("MAE (people)")
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)


def fig_weights(f, path):
    fig, ax = plt.subplots(figsize=(7.5, 3.6))
    ws = [w for w, _ in f["weights"]]; ms = [m for _, m in f["weights"]]
    ax.plot(ws, ms, marker="o", color=BLUE)
    best = min(f["weights"], key=lambda x: x[1])
    ax.scatter([best[0]], [best[1]], s=120, color=GREEN, zorder=3, label=f"chosen: x{best[0]}")
    ax.set_xscale("log"); ax.set_xticks(ws); ax.set_xticklabels([str(w) for w in ws])
    ax.set_xlabel("weight on the newer rows"); ax.set_ylabel("MAE on inner validation")
    ax.set_title("Recency weight chosen on an inner split (check set untouched)", weight="bold")
    ax.legend(); ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout(); fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)


def fig_member_flow(path):
    fig, ax = plt.subplots(figsize=(12, 5.8))
    ax.set_xlim(0, 12); ax.set_ylim(0, 5.8); ax.axis("off")
    w, h = 2.6, 1.25
    steps = [(0.3, 3.4, "1. Udbhav", "invites the 4 members\n(Settings > Collaborators)", BLUE),
             (3.3, 3.4, "2. Each member", "accepts invite, adds Bennett\nemail on GitHub", BLUE),
             (6.3, 3.4, "3. Each member", "makes ONE real commit\nfrom their own account", BLUE),
             (9.3, 3.4, "4. Actions tab", "green tick?\n(no -> fix/revert first)", ORANGE),
             (9.3, 0.7, "5. Everyone", "all pushes done:\nSTOP pushing", GREEN),
             (6.3, 0.7, "6. Each member", f"fills the form ONCE\nbefore {DEADLINE.split(',')[0]}", GREEN),
             (3.3, 0.7, "7. Viva prep", "read docs/VIVA_GUIDE.md\nrun pytest + selfcheck", GREEN)]
    for x, y, t, b, c in steps:
        box(ax, x, y, w, h, t, b, c)
    for (x1, y1, *_), (x2, y2, *_) in zip(steps[:3], steps[1:4]):
        arrow(ax, x1 + w + 0.03, y1 + h / 2, x2 - 0.03, y2 + h / 2)
    arrow(ax, 9.3 + w / 2, 3.37, 9.3 + w / 2, 1.98, color=GREEN)
    ax.text(9.3 + w / 2 + 0.12, 2.68, "yes", color=GREEN, fontsize=9, weight="bold")
    arrow(ax, 9.3 + w / 2 - 0.4, 4.68, 6.3 + w / 2 + 0.4, 4.68, color=RED, rad=0.28)
    ax.text(9.1, 5.38, "no: fix it, then re-check", color=RED, fontsize=9, ha="center")
    arrow(ax, 9.27, 1.32, 6.3 + w + 0.03, 1.32, color=GREEN)
    arrow(ax, 6.27, 1.32, 3.3 + w + 0.03, 1.32, color=GREEN)
    ax.set_title(f"Submission flow for every member - deadline {DEADLINE}", fontsize=13,
                 weight="bold", color=INK)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)


# ======================================================================
# 3. Document content (a list of blocks rendered to both docx and html)
# ======================================================================
def H1(t): return ("h1", t)
def H2(t): return ("h2", t)
def P(t): return ("p", t)
def UL(*items): return ("ul", list(items))
def OL(*items): return ("ol", list(items))
def TABLE(head, rows): return ("table", head, rows)
def IMG(path, cap): return ("img", path, cap)
def CODE(t): return ("code", t)
def NOTE(kind, t): return ("note", kind, t)
def PAGEBREAK(): return ("break",)


def report_blocks(f) -> list:
    k, iss = f["k8s"], f["issues"]
    B = [("title", "Metro Station Crowd Prediction (Dehradun)",
          "SCSE3040 MLOps Mini Project - Group G134 - Problem MP290 - Project report"),
         P(f"Bennett University - Faculty: Dr. Ravi Pratap - Batch 18. Generated {f['generated']} "
           f"from commit `{f['commit']}` by `docs/build_docs.py`; every number below is read from "
           f"the project's own outputs."),
         NOTE("info", f"Repository: {REPO_URL}  |  Live service: {LIVE_URL}  (API docs: {LIVE_URL}/docs)"),
         H1("1. Team"),
         TABLE(["Enrolment", "Name", "Slot", "Role", "Area"],
               [[m["id"], m["name"], m["slot"], m["role"], ", ".join(m["files"][:3]) +
                 (" ..." if len(m["files"]) > 3 else "")] for m in MEMBERS]),
         H1("2. The problem"),
         P("Dehradun Metro Rail Corporation wants to predict `entries_per_hour` - how many people enter "
           "a station in the next hour - so extra gates and staff can be ready in time. It is a "
           "**regression** problem, measured with **MAE** (average size of a mistake, in people)."),
         TABLE(["File", "Rows", "Use"],
               [["data/raw/train.csv", str(f.get("raw_rows", "~1000")), "Jan-Jun 2026, messy; training data"],
                ["data/raw/later.csv", str(f.get("later_rows", 300)), "Jul-Aug 2026, clean; monitoring + retraining"],
                ["data/raw/holdout_features.csv", str(f["pred_n"]), "Sep 2026, no target; final predictions"]]),
         H1("3. Architecture"),
         IMG(FIG / "pipeline_architecture.png", "Figure 1 - pipeline, values filled from the outputs"),
         H1("4. Data version control"),
         UL("`dvc init`, then `dvc add data/raw/train.csv data/raw/later.csv`: the `.dvc` files (md5 + size) "
            "are in git, the CSVs are not (`data/raw/.gitignore`).",
            f"Every MLflow run logs `data_sha256` = `{(f['data_sha256'] or '')[:16]}...`, the SHA-256 of the "
            "original train.csv, so each model traces back to its exact data.",
            "`.gitattributes` marks `*.csv -text` so Windows line endings never change the file hash."),
         H1("5. The seven data problems (src/mp290/profiling.py)"),
         P("Run live with `python -m mp290.profiling`. Each check is a function that returns the matching "
           "block of `findings.yaml`; `cleaning.py` fixes only what the checks found."),
         TABLE(["Problem", "Present", "Details (from findings.yaml)", "Fix in cleaning.py"],
               [["leaking_column", "yes" if iss["leaking_column"]["present"] else "no",
                 str(iss["leaking_column"]["column"]), "column dropped before training"],
                ["unit_mixup", "yes" if iss["unit_mixup"]["present"] else "no",
                 f"{iss['unit_mixup']['column']}, {iss['unit_mixup']['group_value']}, factor {iss['unit_mixup']['factor']}",
                 "affected rows divided by the factor"],
                ["sentinel_value", "yes" if iss["sentinel_value"]["present"] else "no",
                 str(iss["sentinel_value"]["value"]), "-"],
                ["duplicate_rows", "yes" if iss["duplicate_rows"]["present"] else "no",
                 f"{iss['duplicate_rows']['count']} extra copies", "drop_duplicates()"],
                ["stuck_sensor", "yes" if iss["stuck_sensor"]["present"] else "no",
                 str(iss["stuck_sensor"]["column"]), "-"],
                ["target_typos", "yes" if iss["target_typos"]["present"] else "no",
                 f"{iss['target_typos']['count']} targets 10x too big", "integer-divided by 10"],
                ["spelling_variants", "yes" if iss["spelling_variants"]["present"] else "no",
                 str(iss["spelling_variants"]["column"]), "-"]])]
    if f["has_data"]:
        rm = f["rain_means"]
        B.append(UL(
            f"Rows: {f['raw_rows']} as given -> {f['clean_rows']} after cleaning.",
            "Unit mix-up evidence - mean `rain_mm` per line: " +
            ", ".join(f"{k2} {v:.1f}" for k2, v in rm.items()) + ". One line is about 10x smaller "
            "(centimetres typed instead of mm), so wrong = right x 0.1.",
            f"Target typos: sorted targets jump from {f['typo_gap'][0]:,} to {f['typo_gap'][1]:,}; "
            "the values above the gap are about 10x their neighbours.",
            f"No stuck sensor: the longest run of one repeated sensor value covers {f['stuck_days']} days.",
            "The leak: `gate_count_end_of_hour` is counted after the hour ends, is missing from the "
            "holdout file and agrees almost exactly with the target, so it can never be a feature."))
    B += [H1("6. v1 training and MLflow (src/mp290/train.py)"),
          P("Each candidate in `params.yaml` gets its own MLflow run: fit on 80% of cleaned train, MAE on the "
            "other 20% (`mae_val`), then refit on 100% and log the model. Tracking URI `sqlite:///mlflow.db`."),
          TABLE(["Candidate (params.yaml)", "Validation MAE (mlflow.db)"],
                [[n, f"{m:.2f}" + ("  <- v1" if n == f["best_name"] else "")] for n, m in f["candidates"]]),
          UL(f"Best = **{f['best_name']}**, registered as version 1 of "
             f"`{f['findings']['tracking']['registered_model_name']}` (alias `champion` at first).",
             f"`best_run_id` in findings.yaml: `{f['findings']['tracking']['best_run_id']}`.",
             f"mlflow.db holds {f['n_runs']} active runs and registered versions {f['versions']}."),
          H1("7. Prediction service (app/main.py)"),
          TABLE(["Endpoint", "What it does"],
                [["POST /predict", "exactly 8 fields; returns entries_per_hour and model_version"],
                 ["GET /health", '{"status": "ok", "model_loaded": ..., "model_version": ...}'],
                 ["GET /stats", "monitoring numbers read from reports/findings.yaml"],
                 ["GET /", "web dashboard that calls /predict and /stats"]]),
          UL("Client rule 1: `nearby_offices: int = Field(..., le=150)`; rule 2: "
             "`ticket_price_rs: float = Field(..., ge=5)`. Bad input gets **422** before the model runs.",
             "`extra=\"forbid\"`: an extra field (for example the leak column) is also rejected.",
             "JSON logging: `logging` + a JSON formatter, one line per prediction to stdout, no personal data."),
          H1("8. Container, CI, Kubernetes, cloud"),
          TABLE(["Part", "Value (read from the files)"],
                [["Dockerfile base", f["docker_base"]],
                 ["Docker order", "requirements copied + installed before code; EXPOSE 8000; uvicorn 0.0.0.0:8000"],
                 ["CI (.github/workflows/ci.yml)", f"on push + pull_request; {f['ci_runner']}; Python {f['ci_python']}; "
                                                   "pip install -r requirements.txt; pytest -v"],
                 ["K8s Deployment", f"{k['name']}, {k['replicas']} replicas, image {k['image']}, port {k['port']}"],
                 ["K8s probes", f"readiness /health after {k['ready']}s; liveness /health after {k['live']}s"],
                 ["K8s Service", f"{k['svc']} ({k['type']}), port {k['svc_port']} -> {k['target']}"],
                 ["Cloud demo", f"Vercel serverless: {LIVE_URL}"]]),
          H1("9. Monitoring and retraining (monitor.py, retrain.py)"),
          IMG(FIG / "monitoring.png", "Figure 2 - drift, per-line error and the promotion rule"),
          UL(f"PSI (10 bins, edges = train deciles): most drifted column is **{f['most_drifted']}** "
             f"(PSI {f['psi'][f['most_drifted']]:.4f}; above 0.25 means a big shift)."
             + (f" Train range {f['offices_train'][0]}-{f['offices_train'][1]}, later range "
                f"{f['offices_later'][0]}-{f['offices_later'][1]}." if f["has_data"] and f["most_drifted"] == "nearby_offices" else ""),
             "v1 MAE on later.csv per line: " + ", ".join(f"{g} {m:.2f}" for g, m in f["mae_by_group"].items())
             + f" -> worst served: **{f['worst_group']}**.",
             f"later.csv sorted by date: first 70% ({f['first_rows']} rows) joins training, "
             f"last 30% ({f['check_rows']} rows) is the check set."),
          IMG(FIG / "recency_weights.png", "Figure 3 - recency weight chosen without touching the check set"),
          UL(f"v2 = same setting as v1, newer rows weighted x{f['chosen_weight']}.",
             f"Check-set MAE: v1 = {f['v1_check']:.2f}, v2 = {f['v2_check']:.2f} ({f['change_pct']:+.1f}%). "
             f"Rule: promote only if v2 <= {f['promo_bar']:.2f}.",
             f"**Decision: {f['decision']}** - @champion = version {f['champion']}."),
          H1("10. Holdout predictions"),
          P(f"`predictions/holdout_predictions.csv`: {f['pred_n']} rows, columns `record_id,prediction`, "
            f"made by the @champion model (min {f['pred_stats'][0]:.1f}, mean {f['pred_stats'][1]:.1f}, "
            f"max {f['pred_stats'][2]:.1f}). The marking tool scores the MAE."),
          H1("11. Verification (run while building this document)"),
          TABLE(["Check", "Result"], [["pytest", f["pytest"]], ["python -m mp290.selfcheck", f["selfcheck"]]]),
          P("Reproduce on any machine (CSVs copied from the original zip into data/raw/, never via Excel):"),
          CODE("pip install -r requirements.txt\npip install -e .\npython -m mp290.profiling\n"
               "python -m mp290.pipeline        # optional: re-runs training, monitoring, retraining\n"
               "pytest -v\npython -m mp290.selfcheck\nuvicorn app.main:app --port 8000   # then open /docs"),
          NOTE("warn", "The self-check cannot see GitHub: confirm by hand that the repository is public, the "
                       "Actions tab is green and every member has filled the form.")]
    return B


def member_blocks(f) -> list:
    k = f["k8s"]
    iss = f["issues"]
    edit_ideas = {
        "M1": ("src/mp290/profiling.py",
               "a clear comment above `check_unit_mixup` explaining the 0.15 tolerance and why the other "
               "lines must agree first, or a short 'Data problems' section in README.md in your own words"),
        "M2": ("src/mp290/model.py",
               "a comment explaining why degree-2 polynomial features help Ridge follow the curve in "
               "`nearby_offices`, and why the scaler comes before them"),
        "M3": ("tests/test_api.py",
               "one more bad-input case in `test_bad_input_gets_422`, e.g. `(\"rain_mm\", -1.0)` "
               "(rain cannot be negative, the schema has `ge=0`) or `(\"day_type\", \"Holiday\")`"),
        "M4": (".github/workflows/ci.yml",
               "`timeout-minutes: 10` under `test:` so a stuck CI run cannot hang, or a comment in "
               "k8s/deployment.yaml explaining why liveness waits longer than readiness"),
        "M5": ("tests/test_monitoring.py",
               "a small test that `psi()` of a series against itself is close to 0, or a comment in "
               "retrain.py on why the weight is chosen on an inner split"),
    }
    viva = {
        "M1": [("Why is gate_count_end_of_hour a leak?",
                "It is counted after the hour ends; we predict before the hour starts, it is missing from "
                "the holdout file and it agrees almost exactly with the target."),
               ("What is inside a .dvc file?", "The md5, size and path of the CSV - not the data."),
               ("How did you find the unit mix-up?",
                f"Mean rain_mm per line: one line is ~10x smaller; factor {iss['unit_mixup']['factor']} "
                "(cm typed instead of mm). Cleaning divides those rows by the factor."),
               ("Duplicates and typos?", f"{iss['duplicate_rows']['count']} extra copies dropped; "
                f"{iss['target_typos']['count']} targets 10x too big, found by the big gap in sorted targets.")],
        "M2": [("Which models did you try and which won?",
                ", ".join(f"{n} ({m:.2f})" for n, m in f["candidates"]) + f"; {f['best_name']} had the lowest validation MAE."),
               ("Why log data_sha256 in every run?", "Data lineage: it proves which exact train.csv made each model."),
               ("What is the @champion alias?",
                f"A pointer in the registry to the version the service uses; now version {f['champion']}."),
               ("Why fit on 80% then refit on 100%?",
                "80/20 gives an honest validation MAE for choosing; the final v1 uses all the training data.")],
        "M3": [("How are the client rules enforced?",
                "In the pydantic schema: Field(le=150) for nearby_offices, Field(ge=5) for ticket_price_rs; "
                "FastAPI returns 422 before the model is called."),
               ("Why JSON logs to stdout?",
                "One machine-readable line per event; containers and Kubernetes collect stdout; no files, no personal data."),
               ("Why copy requirements.txt before the code in the Dockerfile?",
                "Docker caches the pip install layer, so changing code does not reinstall everything."),
               ("How do the tests work without the model file?",
                "The test builds a tiny model on small in-test data and sets app.main.model directly.")],
        "M4": [("What does ci.yml do?",
                f"On every push: {f['ci_runner']}, Python {f['ci_python']}, pip install -r requirements.txt, pytest."),
               ("Readiness vs liveness?",
                f"Readiness ({k['ready']}s) decides if traffic is sent; liveness ({k['live']}s) decides if the pod is "
                "restarted - it waits longer so a slow start is not killed."),
               ("How does the Service find the Pods?",
                f"Its selector matches the Pod label app: {k['name']}; port {k['svc_port']} forwards to {k['target']}."),
               ("Why do tests not read the CSVs?", "The CSVs are not in git, so CI would fail; tests build their own small data.")],
        "M5": [("What is PSI and what did you find?",
                f"Compares train vs later distributions in 10 bins; {f['most_drifted']} has PSI "
                f"{f['psi'][f['most_drifted']]:.2f} (>0.25 = big shift)."),
               ("Which line is served worst?", f"{f['worst_group']} (v1 MAE {f['mae_by_group'][f['worst_group']]:.2f})."),
               ("How does the promotion rule work?",
                f"Promote only if v2's check MAE <= 0.92 x v1's: {f['v2_check']:.2f} vs bar {f['promo_bar']:.2f} -> {f['decision']}."),
               ("Why choose the recency weight on an inner split?",
                "Choosing it on the check set would leak the answer and make the comparison unfair.")],
    }

    B = [("title", "What every member must do - Group G134 / MP290",
          f"SCSE3040 MLOps - submission and viva checklist - deadline {DEADLINE}"),
         P(f"Generated {f['generated']} from commit `{f['commit']}`. Facts in this guide are read from the "
           f"repository (current state: pytest {f['pytest']}, self-check {f['selfcheck']})."),
         NOTE("warn", f"Deadline: every member fills the form by **{DEADLINE}** (Timely 3/3). "
                      "30 Nov - 4 Dec is the grace period (Timely 2). After 4 Dec: Timely 1. "
                      "If nobody in the group submits, everyone gets 0."),
         H1("1. The rules that decide your marks"),
         UL("**Commit from your own GitHub account.** The tool counts commits per person and checks the parts "
            "you claim in the form against them. Never log in to someone else's account or commit for them.",
            "**The tool marks the last commit made before the LAST member's form time.** So: all pushes "
            "first, then everyone fills the form. Nobody pushes after the forms are in.",
            "**Fill the form once.** Your last response counts; re-filling after the deadline makes it a "
            "grace-period submission.",
            "**Same repository link for everyone:** " + REPO_URL,
            "**Never open train.csv in Excel and save it** - the hash changes and the data counts as 'not yours'.",
            "**Viva = each member separately.** You may be asked to run and change code live. Code you cannot "
            "explain earns 0 for the oral part. If your course asks you to declare AI help, declare it."),
         H1("2. The order to do things in"),
         IMG(FIG / "member_flow.png", "Figure 1 - submission flow"),
         H1("3. Udbhav (repo owner, M5) - do first"),
         OL(f"Open {REPO_URL}/settings/access -> **Add people** -> add the 4 members by GitHub username "
            "(or the email on their GitHub account).",
            "Check the repository is **public**: open the link in a private browser window.",
            "Tell the group: accept the invite, make your commit, wait for green, then fill the form.",
            "Make your own commit if you want one (idea below), then fill the form after everyone has pushed."),
         H1("4. Every member - the same 5 steps"),
         H2("Step 1 - accept the invite and link your email (5 min)"),
         UL("Accept from the e-mail or at " + REPO_URL + "/invitations",
            "GitHub -> Settings -> Emails: add your @bennett.edu.in address, so commits under it count for you."),
         H2("Step 2 - make ONE real commit from your own account (10 min, no install needed)"),
         OL("Open the repository on github.com, click the file named for you below, then the pencil icon (Edit).",
            "Make a small real change that you understand and can explain (ideas in section 5). Keep the "
            "indentation exactly as it is - Python and YAML depend on it.",
            "Click **Commit changes**, write a clear message (e.g. `Data: explain unit-mixup tolerance`), "
            "choose **Commit directly to the main branch**, confirm."),
         P("Prefer the terminal? The same in PowerShell:"),
         CODE(f"git clone {REPO_URL}.git\ncd MLOPS-ASSIGNMENT\n"
              "git config user.name  \"Your Name\"\ngit config user.email \"your-github-email\"\n"
              "# edit your file, then:\ngit pull --rebase origin main\ngit add <your file>\n"
              "git commit -m \"<Area>: <what you changed and why>\"\ngit push origin main"),
         NOTE("info", "No merge conflicts: each member edits a different file, and a commit made on github.com "
                      "always lands on top of the latest main."),
         H2("Step 3 - check the Actions tab is green"),
         UL(f"{REPO_URL}/actions : the newest run must show a green tick.",
            "Red? Open the run, read the error, fix the file - or open your commit and use **Revert**. "
            "Do not fill the form while it is red."),
         H2("Step 4 - fill the form ONCE, after everyone has pushed"),
         UL(f"Form: {FORM_URL} (signed in with your Bennett account).",
            "Group `G134`, problem `MP290`, your GitHub username, repository link " + REPO_URL + ".",
            "Parts, description, files, hours: write **what you actually did, in your own words**. The table "
            "in section 5 shows the planned area for each person - claim only work you really did or reviewed "
            "and can explain. The tool and the viva both check this."),
         H2("Step 5 - prepare for the viva (week of 30 Nov)"),
         UL("Read all of `docs/VIVA_GUIDE.md` (everyone must be able to explain every file).",
            "Practise: `pytest -v`, `python -m mp290.selfcheck`, `python -m mp290.profiling`, "
            f"and the live service {LIVE_URL}/docs."),
         PAGEBREAK(),
         H1("5. Per-member sheet"),
         ]
    for m in MEMBERS:
        file_, idea = edit_ideas[m["slot"]]
        B += [H2(f"{m['slot']} - {m['name']} ({m['id']}) - {m['role']}"),
              TABLE(["Item", "Details"],
                    [["Planned area", ", ".join(m["files"])],
                     ["File to edit for your commit", file_],
                     ["Commit idea", idea]]),
              P("**Viva questions to be ready for** (answers from our own code and outputs):"),
              TABLE(["Question", "Short answer"], [[q, a] for q, a in viva[m["slot"]]])]
    B += [H1("6. Do NOT"),
          UL("Log in to another member's GitHub account or commit under their name.",
             "Push anything after the forms are filled.",
             "Re-fill the form after the deadline.",
             "Open or save train.csv / later.csv in Excel.",
             "Share the problem files or the data with other groups.",
             "Copy-paste a work description you did not write - describe your real work."),
          H1("7. Quick links"),
          TABLE(["What", "Link"],
                [["Repository", REPO_URL], ["Invitations", REPO_URL + "/invitations"],
                 ["Actions (CI)", REPO_URL + "/actions"], ["Contributors", REPO_URL + "/graphs/contributors"],
                 ["Live service", LIVE_URL], ["API docs", LIVE_URL + "/docs"], ["Submission form", FORM_URL]])]
    return B


# ======================================================================
# 4. Renderers
# ======================================================================
def tokens(text):
    out = []
    for i, part in enumerate(text.split("**")):
        for j, sub in enumerate(part.split("`")):
            if sub:
                out.append((sub, i % 2 == 1, j % 2 == 1))
    return out


def shade(cell, hex_fill):
    tcPr = cell._element.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), hex_fill)
    tcPr.append(shd)


def add_runs(par, text, size=None, color=None):
    for seg, bold, code in tokens(text):
        r = par.add_run(seg)
        r.bold = bold
        if code:
            r.font.name = "Consolas"; r.font.color.rgb = RGBColor(0x0e, 0x74, 0x90)
        if size:
            r.font.size = Pt(size)
        if color and not code:
            r.font.color.rgb = color


def to_docx(blocks, path):
    d = docx.Document()
    for s in d.sections:
        s.top_margin = s.bottom_margin = Inches(0.7)
        s.left_margin = s.right_margin = Inches(0.8)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(10.5)
    for b in blocks:
        kind = b[0]
        if kind == "title":
            p = d.add_paragraph(); r = p.add_run(b[1]); r.bold = True; r.font.size = Pt(22)
            r.font.color.rgb = RGBColor(0x0f, 0x17, 0x2a)
            p = d.add_paragraph(); r = p.add_run(b[2]); r.font.size = Pt(12)
            r.font.color.rgb = RGBColor(0x47, 0x55, 0x69)
        elif kind in ("h1", "h2"):
            h = d.add_heading(level=1 if kind == "h1" else 2)
            add_runs(h, b[1])
        elif kind == "p":
            add_runs(d.add_paragraph(), b[1])
        elif kind in ("ul", "ol"):
            for it in b[1]:
                add_runs(d.add_paragraph(style="List Bullet" if kind == "ul" else "List Number"), it)
        elif kind == "table":
            head, rows = b[1], b[2]
            t = d.add_table(rows=1, cols=len(head)); t.style = "Table Grid"
            t.alignment = WD_TABLE_ALIGNMENT.CENTER
            for i, hd in enumerate(head):
                c = t.rows[0].cells[i]; c.text = ""
                add_runs(c.paragraphs[0], hd, size=10, color=RGBColor(255, 255, 255))
                for r in c.paragraphs[0].runs:
                    r.bold = True
                shade(c, "0E7490")
            for row in rows:
                cells = t.add_row().cells
                for i, val in enumerate(row):
                    cells[i].text = ""
                    add_runs(cells[i].paragraphs[0], str(val), size=9.5)
            d.add_paragraph()
        elif kind == "img":
            d.add_picture(str(b[1]), width=Inches(6.8))
            p = d.add_paragraph(); r = p.add_run(b[2]); r.italic = True; r.font.size = Pt(9)
        elif kind == "code":
            t = d.add_table(rows=1, cols=1); c = t.cell(0, 0); shade(c, "F1F5F9")
            r = c.paragraphs[0].add_run(b[1]); r.font.name = "Consolas"; r.font.size = Pt(9.5)
            d.add_paragraph()
        elif kind == "note":
            t = d.add_table(rows=1, cols=1); c = t.cell(0, 0)
            shade(c, "FEF3C7" if b[1] == "warn" else "E0F2FE")
            add_runs(c.paragraphs[0], ("Important: " if b[1] == "warn" else "Note: ") + b[2])
            d.add_paragraph()
        elif kind == "break":
            d.add_page_break()
    d.save(path)


URL = re.compile(r"(https?://[^\s<]*[^\s<.,;:)])")


def inline_html(text):
    out = []
    for seg, bold, code in tokens(text):
        s = html.escape(seg)
        if code:
            s = f"<code>{s}</code>"
        else:
            s = URL.sub(r'<a href="\1">\1</a>', s)
        out.append(f"<strong>{s}</strong>" if bold else s)
    return "".join(out)


CSS = """
body{font-family:Segoe UI,Calibri,Arial,sans-serif;color:#0f172a;max-width:980px;margin:32px auto;padding:0 20px;line-height:1.55}
h1.t{font-size:30px;margin:0}.sub{color:#475569;font-size:16px;margin:4px 0 18px}
h1{font-size:21px;color:#0e7490;border-bottom:2px solid #e2e8f0;padding-bottom:4px;margin-top:32px}
h2{font-size:16px;margin-top:22px}table{border-collapse:collapse;width:100%;margin:10px 0 16px;font-size:14px}
th{background:#0e7490;color:#fff;text-align:left}th,td{border:1px solid #cbd5e1;padding:6px 9px;vertical-align:top}
tr:nth-child(even) td{background:#f8fafc}code{background:#f1f5f9;color:#0e7490;padding:1px 4px;border-radius:4px;font-family:Consolas,monospace}
pre{background:#f1f5f9;padding:12px;border-radius:8px;overflow:auto;font-family:Consolas,monospace;font-size:13px}
figure{margin:14px 0}figure img{width:100%;border:1px solid #e2e8f0;border-radius:8px}figcaption{color:#475569;font-size:13px;font-style:italic}
.note{padding:10px 14px;border-radius:8px;margin:12px 0;border-left:5px solid #0284c7;background:#e0f2fe}
.warn{border-left-color:#d97706;background:#fef3c7}a{color:#0369a1}
@media print{body{margin:0}.pb{page-break-after:always}}
"""


def to_html(blocks, path, title):
    parts = [f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><title>{html.escape(title)}</title>"
             f"<meta name='viewport' content='width=device-width,initial-scale=1'><style>{CSS}</style></head><body>"]
    for b in blocks:
        kind = b[0]
        if kind == "title":
            parts.append(f"<h1 class='t'>{inline_html(b[1])}</h1><div class='sub'>{inline_html(b[2])}</div>")
        elif kind in ("h1", "h2"):
            parts.append(f"<{kind}>{inline_html(b[1])}</{kind}>")
        elif kind == "p":
            parts.append(f"<p>{inline_html(b[1])}</p>")
        elif kind in ("ul", "ol"):
            parts.append(f"<{kind}>" + "".join(f"<li>{inline_html(i)}</li>" for i in b[1]) + f"</{kind}>")
        elif kind == "table":
            head = "".join(f"<th>{inline_html(h)}</th>" for h in b[1])
            rows = "".join("<tr>" + "".join(f"<td>{inline_html(str(v))}</td>" for v in r) + "</tr>" for r in b[2])
            parts.append(f"<table><tr>{head}</tr>{rows}</table>")
        elif kind == "img":
            data = base64.b64encode(Path(b[1]).read_bytes()).decode()
            parts.append(f"<figure><img alt='{html.escape(b[2])}' src='data:image/png;base64,{data}'>"
                         f"<figcaption>{html.escape(b[2])}</figcaption></figure>")
        elif kind == "code":
            parts.append(f"<pre>{html.escape(b[1])}</pre>")
        elif kind == "note":
            parts.append(f"<div class='note {'warn' if b[1] == 'warn' else ''}'>{inline_html(b[2])}</div>")
        elif kind == "break":
            parts.append("<div class='pb'></div>")
    parts.append("</body></html>")
    Path(path).write_text("".join(parts), encoding="utf-8")


# ======================================================================
def main():
    FIG.mkdir(parents=True, exist_ok=True)
    f = gather()
    fig_architecture(f, FIG / "pipeline_architecture.png")
    fig_monitoring(f, FIG / "monitoring.png")
    fig_weights(f, FIG / "recency_weights.png")
    fig_member_flow(FIG / "member_flow.png")

    outputs = []
    for blocks, stem, title in [(report_blocks(f), "G134_MP290_Project_Report", "G134 MP290 Project Report"),
                                (member_blocks(f), "G134_Member_Tasks", "G134 Member Tasks")]:
        to_docx(blocks, DOCS / f"{stem}.docx")
        to_html(blocks, DOCS / f"{stem}.html", title)
        outputs += [DOCS / f"{stem}.docx", DOCS / f"{stem}.html"]

    copy_to = os.environ.get("COPY_TO")          # optional extra folder, e.g. Downloads
    if copy_to:
        for p in outputs:
            shutil.copy2(p, Path(copy_to) / p.name)
    print(f"pytest: {f['pytest']} | selfcheck: {f['selfcheck']} | commit {f['commit']}")
    for p in outputs:
        print(f"wrote {p.relative_to(ROOT)} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
