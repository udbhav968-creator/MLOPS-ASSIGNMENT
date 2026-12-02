"""
Stage 4 monitoring: drift (PSI) and per-group error.

PSI (Population Stability Index), 10 bins:
  * bin edges = deciles of the REFERENCE data (cleaned train.csv); the outer
    edges are opened to -inf / +inf so every new value lands in some bin
  * expected % = share of train rows in each bin, actual % = share of later rows
  * PSI = sum over bins of (actual% - expected%) * ln(actual% / expected%)
  * a tiny epsilon stops ln(0) when a bin is empty
Rule of thumb: < 0.1 stable, 0.1 - 0.25 moderate shift, > 0.25 big shift.

A reference profile stores the bin edges and expected shares of the training
data, so drift can be measured later without the training data itself (in CI,
or inside the prediction service). psi_from_profile gives exactly the same
number as psi on the original data.
"""

import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error

EPS = 1e-4


def psi(reference: pd.Series, current: pd.Series, bins: int = 10) -> float:
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    expected = np.histogram(reference, edges)[0] / len(reference)
    actual = np.histogram(current, edges)[0] / len(current)
    expected = np.clip(expected, EPS, None)
    actual = np.clip(actual, EPS, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def psi_table(reference: pd.DataFrame, current: pd.DataFrame,
              columns: list[str], bins: int = 10) -> dict:
    return {c: round(psi(reference[c], current[c], bins), 4) for c in columns}


def column_profile(reference: pd.Series, bins: int = 10) -> dict:
    """Inner bin edges and expected share per bin, as plain lists (JSON can't store inf)."""
    edges = np.unique(np.quantile(reference, np.linspace(0, 1, bins + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    expected = np.histogram(reference, edges)[0] / len(reference)
    return {"edges": [float(e) for e in edges[1:-1]],
            "expected": [float(x) for x in expected],
            "min": float(reference.min()), "max": float(reference.max()),
            "mean": round(float(reference.mean()), 4)}


def reference_profile(reference: pd.DataFrame, columns: list[str], bins: int = 10,
                      group_col: str | None = None) -> dict:
    """Everything needed to measure drift later, without the reference data."""
    profile = {"rows": int(len(reference)), "bins": bins,
               "columns": {c: column_profile(reference[c], bins) for c in columns}}
    if group_col:
        shares = reference[group_col].value_counts(normalize=True).sort_index()
        profile["group_column"] = group_col
        profile["group_share"] = {str(k): round(float(v), 4) for k, v in shares.items()}
    return profile


def psi_from_profile(col_profile: dict, current) -> float:
    """PSI of new values against one column of a reference profile."""
    edges = np.array([-np.inf, *col_profile["edges"], np.inf])
    actual = np.histogram(np.asarray(current, dtype=float), edges)[0] / len(current)
    expected = np.clip(np.asarray(col_profile["expected"]), EPS, None)
    actual = np.clip(actual, EPS, None)
    return float(np.sum((actual - expected) * np.log(actual / expected)))


def mae_by_group(model, df: pd.DataFrame, features: list[str], target: str,
                 group_col: str) -> dict:
    preds = model.predict(df[features])
    out = {}
    for group, idx in df.groupby(group_col).groups.items():
        rows = df.index.get_indexer(idx)
        out[group] = round(float(mean_absolute_error(df[target].iloc[rows], preds[rows])), 2)
    return out
