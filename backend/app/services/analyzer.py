# app/services/analyzer.py

from __future__ import annotations

import numpy as np

import pandas as pd

from typing import Dict, Any

from ..core.data_preprocessor import clean_and_flag

from ..core.risk_scorer import score_rules

from ..core.ml_detector import run_ensemble

from ..core.config import RULE_WEIGHT, ML_WEIGHT

def risk_bucket(score_0_1: float) -> str:

    s = score_0_1

    if s >= 0.70: return "CRITICAL"

    if s >= 0.50: return "HIGH"

    if s >= 0.30: return "MEDIUM"

    return "LOW"

def analyze_journal(df: pd.DataFrame) -> Dict[str, Any]:

    # 1) clean + flag (keep all risky rows, create __retain_for_ml)

    dfc, summary = clean_and_flag(df)

    # rows eligible for ML

    ml_mask = dfc["__retain_for_ml"].fillna(False)

    df_ml = dfc.loc[ml_mask].copy()

    # 2) rule scoring (all rows get rule score)

    rule = score_rules(dfc)

    dfc = pd.concat([dfc, rule], axis=1)

    # 3) ML ensemble (only retained rows)

    if not df_ml.empty:

        ml = run_ensemble(df_ml)

        dfc = dfc.join(ml, how="left")

    else:

        dfc["__ml_ensemble"] = 0.0

        dfc["__ml_if"] = 0.0

        dfc["__ml_lof"] = 0.0

        dfc["__ml_ocsvm"] = 0.0

    dfc["__ml_ensemble"] = dfc["__ml_ensemble"].fillna(0.0)

    # 4) fuse scores

    dfc["__anomaly_score"] = (

        RULE_WEIGHT * dfc["__rule_score"].clip(0,1) +

        ML_WEIGHT   * dfc["__ml_ensemble"].clip(0,1)

    ).clip(0,1)

    # 5) reason: prefer rule reasons; append ML tag if ML high

    ml_tag = np.where(dfc["__ml_ensemble"] >= 0.7, "ml-high", "")

    dfc["__anomaly_reason"] = (

        dfc["__rule_reason"].fillna("") + 

        np.where(ml_tag!="", (np.where(dfc["__rule_reason"].str.len()>0, "; ", "") + ml_tag), "")

    ).str.strip("; ").str.replace(r"\s{2,}", " ", regex=True)

    # 6) bucket + risk score (0–100)

    dfc["__risk_level"] = dfc["__anomaly_score"].apply(risk_bucket)

    dfc["__risk_score"] = (dfc["__anomaly_score"] * 100).round(0).astype(int)

    # 7) anomalies view (sort)

    anomalies = dfc.sort_values("__anomaly_score", ascending=False).copy()

    # 8) top-level metrics

    total = int(len(dfc))

    anomalies_n = int((dfc["__anomaly_score"] >= 0.30).sum())  # threshold for "count"

    anomaly_rate = round(100*anomalies_n/max(total,1), 1)

    results = {

        "summary": {

            "total_rows": total,

            "anomalies_detected": anomalies_n,

            "anomaly_rate_pct": anomaly_rate,

            "preprocess": summary,

            "model_notes": {

                "rule_weight": RULE_WEIGHT,

                "ml_weight": ML_WEIGHT,

            }

        },

        "anomalies": anomalies,         # DataFrame (Cursor can render as table)

        "dataset": dfc,                 # full enriched frame

    }

    return results


