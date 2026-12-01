"""
Check a new batch of data for drift before trusting the model on it.

    python -m mp290.drift_check data/raw/later.csv
    python -m mp290.drift_check data/raw/holdout_features.csv --json

It compares every numeric feature of the new file with the cleaned train.csv
using PSI (same method as monitor.py) and flags columns above the alert
threshold in params.yaml (monitoring.psi_alert_threshold, default 0.25).

Exit code 0 = no drift, 1 = drift alert, 2 = the file is missing columns.
The exit code lets a scheduled job or a CI step stop when the data has moved.
"""

import argparse
import json
import sys

import pandas as pd

from mp290.cleaning import load_clean_train
from mp290.config import feature_lists, load_params
from mp290.monitor import psi_table

DEFAULT_THRESHOLD = 0.25


def drift_alerts(reference: pd.DataFrame, current: pd.DataFrame, columns: list[str],
                 bins: int = 10, threshold: float = DEFAULT_THRESHOLD) -> dict:
    """PSI per column, and the columns above the threshold, biggest first."""
    scores = psi_table(reference, current, columns, bins)
    drifted = sorted((c for c, v in scores.items() if v > threshold),
                     key=lambda c: scores[c], reverse=True)
    return {"threshold": threshold, "psi": scores, "drifted": drifted, "alert": bool(drifted)}


def missing_columns(df: pd.DataFrame, columns: list[str]) -> list[str]:
    return [c for c in columns if c not in df.columns]


def label(value: float) -> str:
    return "big shift" if value > 0.25 else "moderate" if value > 0.1 else "stable"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PSI drift check against cleaned train.csv")
    parser.add_argument("path", help="CSV file with the numeric feature columns")
    parser.add_argument("--json", action="store_true", help="print the result as JSON")
    args = parser.parse_args(argv)

    params = load_params()
    numeric, _, _ = feature_lists(params)
    monitoring = params.get("monitoring", {})
    threshold = monitoring.get("psi_alert_threshold", DEFAULT_THRESHOLD)

    current = pd.read_csv(args.path)
    missing = missing_columns(current, numeric)
    if missing:
        print(f"{args.path} is missing columns: {missing}", file=sys.stderr)
        return 2

    result = drift_alerts(load_clean_train(params), current, numeric,
                          monitoring.get("psi_bins", 10), threshold)
    result["file"] = args.path
    result["rows"] = len(current)

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"Drift check: {args.path} ({len(current)} rows) vs cleaned train.csv")
        print(f"{'column':18s} {'PSI':>8s}  reading")
        for col, value in result["psi"].items():
            flag = "  <-- ALERT" if col in result["drifted"] else ""
            print(f"{col:18s} {value:8.4f}  {label(value)}{flag}")
        if result["alert"]:
            print(f"\nDRIFT ALERT (PSI > {threshold}): {', '.join(result['drifted'])}")
        else:
            print(f"\nNo drift above {threshold}.")
    return 1 if result["alert"] else 0


if __name__ == "__main__":
    sys.exit(main())
