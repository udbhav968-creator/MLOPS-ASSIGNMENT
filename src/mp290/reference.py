"""
Build the reference profile used for drift monitoring.

    python -m mp290.reference

It cleans train.csv exactly as training does, then saves, for every numeric
feature, the PSI bin edges and the share of training rows in each bin, plus the
share of each metro line. The file (reports/reference_profile.json) is small
and committed, so the prediction service and the scheduled monitoring job can
measure drift without access to the training data.
"""

import json

from mp290.cleaning import load_clean_train
from mp290.config import feature_lists, file_sha256, load_params, path_of
from mp290.monitor import reference_profile

DEFAULT_PATH = "reports/reference_profile.json"


def build(params: dict) -> dict:
    numeric, _, _ = feature_lists(params)
    monitoring = params.get("monitoring", {})
    profile = reference_profile(load_clean_train(params), numeric,
                                monitoring.get("psi_bins", 10),
                                params["features"].get("group_column"))
    profile["source"] = "cleaned " + params["data"]["train"]
    profile["data_sha256"] = file_sha256(path_of(params["data"]["train"]))
    profile["psi_alert_threshold"] = monitoring.get("psi_alert_threshold", 0.25)
    return profile


def main() -> str:
    params = load_params()
    path = path_of(params.get("outputs", {}).get("reference_profile", DEFAULT_PATH))
    path.parent.mkdir(parents=True, exist_ok=True)
    profile = build(params)
    path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {path.name}: {len(profile['columns'])} columns, {profile['rows']} reference rows")
    return str(path)


if __name__ == "__main__":
    main()
