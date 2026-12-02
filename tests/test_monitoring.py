"""PSI and the client's promotion rule."""

import numpy as np
import pandas as pd

from mp290.monitor import psi
from mp290.retrain import should_promote, split_later


def test_psi_is_small_for_same_data_and_big_for_shift():
    rng = np.random.default_rng(1)
    a = pd.Series(rng.normal(40, 10, 2000))
    assert psi(a, pd.Series(rng.normal(40, 10, 2000))) < 0.1
    assert psi(a, pd.Series(rng.normal(80, 10, 2000))) > 0.25


def test_promotion_rule_needs_8_percent():
    assert should_promote(100.0, 92.0, 0.08)        # exactly 8% lower: promote
    assert not should_promote(100.0, 93.0, 0.08)    # 7% lower: keep
    assert not should_promote(100.0, 120.0, 0.08)   # worse: keep


def test_split_later_is_by_date():
    df = pd.DataFrame({"record_id": list("abcdefghij"),
                       "date": [f"2026-07-{d:02d}" for d in [10, 1, 9, 2, 8, 3, 7, 4, 6, 5]]})
    first, last = split_later(df, 0.7)
    assert len(first) == 7 and len(last) == 3
    assert first["date"].max() < last["date"].min()


def test_drift_alerts_flag_only_shifted_columns():
    from mp290.drift_check import drift_alerts
    rng = np.random.default_rng(2)
    ref = pd.DataFrame({"a": rng.normal(40, 10, 2000), "b": rng.normal(5, 1, 2000)})
    cur = pd.DataFrame({"a": rng.normal(80, 10, 2000), "b": rng.normal(5, 1, 2000)})
    result = drift_alerts(ref, cur, ["a", "b"], threshold=0.25)
    assert result["alert"] is True and result["drifted"] == ["a"]
    assert drift_alerts(ref, ref, ["a", "b"])["alert"] is False


def test_drift_check_reports_missing_columns():
    from mp290.drift_check import missing_columns
    df = pd.DataFrame({"hour": [1], "temp_c": [20.0]})
    assert missing_columns(df, ["hour", "temp_c", "rain_mm"]) == ["rain_mm"]


def test_profile_psi_equals_psi_on_the_data():
    from mp290.monitor import column_profile, psi_from_profile
    rng = np.random.default_rng(3)
    ref = pd.Series(rng.integers(0, 80, 1000))        # integer column with ties, like hour
    cur = pd.Series(rng.integers(40, 120, 300))
    assert abs(psi_from_profile(column_profile(ref), cur) - psi(ref, cur)) < 1e-12


def test_reference_profile_is_json_safe_and_has_group_shares():
    import json

    from mp290.monitor import reference_profile
    df = pd.DataFrame({"a": np.arange(100.0), "line": ["Red Line"] * 30 + ["Blue Line"] * 70})
    profile = reference_profile(df, ["a"], group_col="line")
    json.dumps(profile, allow_nan=False)                 # no inf / nan anywhere
    assert sum(profile["columns"]["a"]["expected"]) == 1.0
    assert profile["group_share"] == {"Blue Line": 0.7, "Red Line": 0.3}


def test_drift_alerts_from_profile_match_the_data_version():
    from mp290.drift_check import (
        drift_alerts,
        drift_alerts_from_profile,
        markdown_report,
    )
    from mp290.monitor import reference_profile
    rng = np.random.default_rng(4)
    ref = pd.DataFrame({"a": rng.normal(40, 10, 1000), "b": rng.normal(5, 1, 1000)})
    cur = pd.DataFrame({"a": rng.normal(80, 10, 300), "b": rng.normal(5, 1, 300)})
    from_data = drift_alerts(ref, cur, ["a", "b"])
    from_profile = drift_alerts_from_profile(reference_profile(ref, ["a", "b"]), cur, ["a", "b"])
    assert from_profile == from_data and from_profile["drifted"] == ["a"]
    report = markdown_report({**from_profile, "file": "x.csv", "rows": 300}, "test")
    assert "DRIFT ALERT" in report and "| a |" in report
