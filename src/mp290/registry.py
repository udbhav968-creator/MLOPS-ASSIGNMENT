"""
Model registry tools: see every version, and restore (roll back) the champion.

    python -m mp290.registry list                  # versions, metrics, which is champion
    python -m mp290.registry restore --version 1   # make version 1 the champion again
    python -m mp290.registry rollback --version 1  # same command, other name
    python -m mp290.registry history               # every registration and restore

A restore does three things, in this order:
  1. puts that version's model in models/model.joblib, from models/archive/
     (written by the pipeline) or, if missing, from the MLflow artifacts
  2. moves the @champion alias in the MLflow registry to that version
  3. updates models/model_meta.json and appends to reports/model_history.jsonl
If step 1 fails, nothing else changes. Restart the API to serve the restored model.

findings.yaml records the champion chosen by the promotion rule. Restoring
another version is for incidents and for demonstrating rollback; restore that
version again before committing, or the self-check reports a mismatch.
"""

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

import joblib

from mp290.config import load_params, path_of

ALIAS = "champion"
DEFAULTS = {"model_archive": "models/archive", "model_meta": "models/model_meta.json",
            "model_history": "reports/model_history.jsonl", "model_path": "models/model.joblib"}


def output_path(params: dict, key: str) -> Path:
    return path_of(params.get("outputs", {}).get(key, DEFAULTS[key]))


def archive_path(archive_dir: Path, version) -> Path:
    return Path(archive_dir) / f"model_v{version}.joblib"


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------- reading the registry ----------

def champion_version(client, name: str) -> str | None:
    aliases = getattr(client.get_registered_model(name), "aliases", {}) or {}
    version = aliases.get(ALIAS)
    return str(version) if version is not None else None


def list_versions(client, name: str, archive_dir: Path | None = None) -> list[dict]:
    """One row per registered version, oldest first."""
    champ = champion_version(client, name)
    rows = []
    for mv in client.search_model_versions(f"name='{name}'"):
        run = client.get_run(mv.run_id)
        metrics = run.data.metrics
        rows.append({
            "version": str(mv.version),
            "champion": str(mv.version) == champ,
            "run_id": mv.run_id,
            "run_name": getattr(run.info, "run_name", None),
            "mae_val": metrics.get("mae_val"),
            "mae_check": metrics.get("mae_check_v2"),
            "archived": bool(archive_dir) and archive_path(archive_dir, mv.version).exists(),
        })
    return sorted(rows, key=lambda r: int(r["version"]))


# ---------- writing ----------

def write_meta(meta_path: Path, name: str, version, run_id: str | None, source: str) -> dict:
    meta = {"registered_model": name, "version": int(version), "alias": ALIAS,
            "run_id": run_id, "source": source, "updated": now()}
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_path.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
    return meta


def append_history(history_path: Path, event: dict) -> None:
    history_path.parent.mkdir(parents=True, exist_ok=True)
    with open(history_path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"time": now(), **event}) + "\n")


def read_history(history_path: Path) -> list[dict]:
    if not history_path.exists():
        return []
    return [json.loads(line) for line in history_path.read_text(encoding="utf-8").splitlines() if line]


def restore_model_file(version, archive_dir: Path, model_path: Path, loader=None) -> str:
    """Put one version's model at model_path. Returns where it came from."""
    model_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = model_path.with_suffix(".tmp")
    archived = archive_path(archive_dir, version)
    if archived.exists():
        shutil.copyfile(archived, tmp)
        source = f"archive {archived.name}"
    elif loader is not None:
        joblib.dump(loader(version), tmp)
        source = "mlflow artifacts"
    else:
        raise FileNotFoundError(f"no archive {archived} and no MLflow loader for version {version}")
    joblib.load(tmp)                              # refuse a file that does not load
    os.replace(tmp, model_path)                   # swap in one step
    return source


def restore(client, name: str, version, archive_dir: Path, model_path: Path,
            meta_path: Path, history_path: Path, loader=None, reason: str = "manual") -> dict:
    version = str(version)
    known = {str(mv.version): mv for mv in client.search_model_versions(f"name='{name}'")}
    if version not in known:
        raise ValueError(f"version {version} is not registered (have {sorted(known, key=int)})")
    previous = champion_version(client, name)
    source = restore_model_file(version, archive_dir, model_path, loader)
    client.set_registered_model_alias(name, ALIAS, version)
    write_meta(meta_path, name, version, known[version].run_id, source)
    event = {"event": "restore", "from_version": previous, "to_version": version,
             "source": source, "reason": reason}
    append_history(history_path, event)
    return event


# ---------- command line ----------

def fmt(value) -> str:
    return f"{value:.2f}" if value is not None else "-"


def mlflow_client(params: dict):
    import mlflow
    from mlflow.tracking import MlflowClient
    mlflow.set_tracking_uri(params["mlflow"]["tracking_uri"])
    return MlflowClient()


def mlflow_loader(name: str):
    import mlflow.sklearn
    return lambda version: mlflow.sklearn.load_model(f"models:/{name}/{version}")


def findings_champion(params: dict) -> int | None:
    import yaml
    try:
        with open(path_of(params["outputs"]["findings"]), encoding="utf-8") as f:
            return (yaml.safe_load(f) or {}).get("tracking", {}).get("champion_version")
    except OSError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="MP290 model registry: list and restore versions")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list", help="show registered versions")
    r = sub.add_parser("restore", aliases=["rollback"], help="make a version the champion")
    r.add_argument("--version", required=True)
    r.add_argument("--reason", default="manual restore")
    sub.add_parser("history", help="show registrations and restores")
    args = parser.parse_args(argv)

    params = load_params()
    name = params["mlflow"]["registered_model_name"]
    archive_dir = output_path(params, "model_archive")
    history_path = output_path(params, "model_history")

    if args.command == "history":
        for e in read_history(history_path):
            detail = {k: v for k, v in e.items() if k not in ("time", "event")}
            print(f"{e['time']}  {e['event']:9s} {detail}")
        return 0

    client = mlflow_client(params)
    if args.command == "list":
        print(f"registered model: {name}")
        print(f"{'version':>7s}  {'champion':8s}  {'mae_val':>8s}  {'mae_check':>9s}  {'archived':8s}  run")
        for row in list_versions(client, name, archive_dir):
            print(f"{row['version']:>7s}  {'@' + ALIAS if row['champion'] else '':8s}  "
                  f"{fmt(row['mae_val']):>8s}  {fmt(row['mae_check']):>9s}  "
                  f"{'yes' if row['archived'] else 'no':8s}  {row['run_name']} ({row['run_id'][:8]})")
        return 0

    try:
        event = restore(client, name, args.version, archive_dir,
                        output_path(params, "model_path"), output_path(params, "model_meta"),
                        history_path, mlflow_loader(name), args.reason)
    except (ValueError, FileNotFoundError, OSError) as err:
        print(f"restore failed, nothing changed: {err}", file=sys.stderr)
        return 1
    print(f"champion: version {event['from_version']} -> {event['to_version']} ({event['source']})")
    print("restart the API to serve it.")
    decided = findings_champion(params)
    if decided is not None and str(decided) != event["to_version"]:
        print(f"note: findings.yaml records version {decided} as champion (promotion rule). "
              f"Run `python -m mp290.registry restore --version {decided}` before committing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
