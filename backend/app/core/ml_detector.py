# app/core/ml_detector.py

from __future__ import annotations

import numpy as np

import pandas as pd

from typing import Dict

from sklearn.preprocessing import StandardScaler

from sklearn.ensemble import IsolationForest

from sklearn.neighbors import LocalOutlierFactor

from sklearn.svm import OneClassSVM

from .config import ML_CONTAMINATION

def _feature_matrix(df: pd.DataFrame) -> pd.DataFrame:

    # Minimal robust feature set (add more if available)

    X = pd.DataFrame(index=df.index)

    # Try multiple column names for amount

    if "amount" in df.columns:

        X["amount"] = df["amount"].astype(float)

    elif "_amount_norm" in df.columns:

        X["amount"] = df["_amount_norm"].astype(float)

    elif "amount_signed" in df.columns:

        X["amount"] = df["amount_signed"].abs().astype(float)

    else:

        X["amount"] = 0.0

    X["month"]        = df.get("_month", df.get("month", 0))

    X["day_of_week"]  = df.get("_day_of_week", df.get("day_of_week", 0))

    X["hour"]         = df.get("_hour", df.get("hour", 12)).fillna(12)

    # flags as 0/1

    for c in [col for col in df.columns if col.startswith("_is_")]:

        X[c] = df[c].astype(int)

    X = X.replace([np.inf, -np.inf], np.nan).fillna(0)

    return X

def _normalize(scores: np.ndarray) -> np.ndarray:

    # map raw anomaly "higher is worse" to 0–1

    s = scores.astype(float)

    if np.isnan(s).all():

        return np.zeros_like(s)

    s = (s - np.nanmin(s)) / (np.nanmax(s) - np.nanmin(s) + 1e-9)

    return s

def run_ensemble(df: pd.DataFrame) -> pd.DataFrame:

    """Return ML ensemble score (0–1) and model columns."""

    X = _feature_matrix(df)

    scaler = StandardScaler()

    Xs = scaler.fit_transform(X.values)

    # IF (higher score => more anomalous via -score_samples)

    if_model = IsolationForest(

        n_estimators=200, contamination=ML_CONTAMINATION, random_state=42

    ).fit(Xs)

    if_raw = -if_model.score_samples(Xs)

    # LOF (negative_outlier_factor_ more negative => worse)

    lof_model = LocalOutlierFactor(

        n_neighbors=20, contamination=ML_CONTAMINATION, novelty=False

    )

    lof_pred = lof_model.fit_predict(Xs)

    lof_raw  = -lof_model.negative_outlier_factor_

    # Ensure same direction

    lof_raw = np.where(lof_pred == -1, lof_raw, np.minimum(lof_raw, np.nanmedian(lof_raw)))

    # OCSVM (decision_function: smaller => more anomalous)

    oc = OneClassSVM(kernel="rbf", gamma="scale", nu=ML_CONTAMINATION)

    oc.fit(Xs)

    oc_raw = -oc.decision_function(Xs)

    if_s = _normalize(if_raw)

    lof_s = _normalize(lof_raw)

    oc_s  = _normalize(oc_raw)

    # simple mean ensemble

    ens = np.nanmean(np.vstack([if_s, lof_s, oc_s]), axis=0)

    return pd.DataFrame({

        "__ml_if": if_s,

        "__ml_lof": lof_s,

        "__ml_ocsvm": oc_s,

        "__ml_ensemble": ens

    }, index=df.index)

