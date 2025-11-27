# app/core/risk_scorer.py

from __future__ import annotations

import numpy as np

import pandas as pd

from typing import Dict, List

from .config import (

    RULE_WEIGHTS, MATERIALITY_ABS, ROUND_MIN, WEEKEND_MIN, MONTHEND_MIN,

    BASE_CURRENCY, MAX_REASONS_PER_ROW

)

CORE_RULES = [

    "_is_duplicate","_is_unbalanced","_is_negative_debit","_is_negative_credit",

    "_is_manual_entry","_is_reversal_entry","_is_keyword_match"

]

CONTEXT_RULES = ["_is_afterhours","_is_weekend","_is_month_end"]

VALUE_RULES = ["_is_round_amount","_is_large_amount","_is_foreign_currency"]

def _amt(row) -> float:

    try: 
        # Try both 'amount' and '_amount_norm' columns
        amt = row.get("amount") or row.get("_amount_norm") or row.get("amount_signed")
        return float(amt) if amt is not None and not pd.isna(amt) else np.nan
    except: 
        return np.nan

def _ccy(row) -> str:

    c = str(row.get("currency", "") or "").upper()

    return c if c else BASE_CURRENCY

def _applies(rule: str, row: pd.Series) -> bool:

    """Gate some rules by amount/currency thresholds."""

    amount = abs(_amt(row))

    ccy = _ccy(row)

    if rule == "_is_round_amount":

        min_amt = ROUND_MIN.get(ccy, ROUND_MIN.get(BASE_CURRENCY, 0))

        return amount >= min_amt

    if rule == "_is_large_amount":

        min_amt = MATERIALITY_ABS.get(ccy, MATERIALITY_ABS.get(BASE_CURRENCY, 0))

        return amount >= min_amt

    if rule == "_is_weekend":

        min_amt = WEEKEND_MIN.get(ccy, WEEKEND_MIN.get(BASE_CURRENCY, 0))

        return amount >= min_amt

    if rule == "_is_month_end":

        min_amt = MONTHEND_MIN.get(ccy, MONTHEND_MIN.get(BASE_CURRENCY, 0))

        return amount >= min_amt

    if rule == "_is_foreign_currency":

        return _ccy(row) != BASE_CURRENCY

    return True

def score_rules(df: pd.DataFrame) -> pd.DataFrame:

    """Compute rule score (0–1) + concise reason string per row."""

    rule_cols = [c for c in RULE_WEIGHTS.keys() if c in df.columns]

    scores = np.zeros(len(df), dtype=float)

    reasons: List[List[str]] = [[] for _ in range(len(df))]

    for rule in rule_cols:

        w = RULE_WEIGHTS[rule]

        hits = df[rule].fillna(False).astype(bool).values

        for i, hit in enumerate(hits):

            if not hit: 

                continue

            row = df.iloc[i]

            if not _applies(rule, row):

                continue

            scores[i] += w

            # pretty reason text

            pretty = rule.replace("_is_", "").replace("_", " ")

            reasons[i].append(pretty)

    # cap score at 1.0, keep top N reasons

    scores = np.clip(scores, 0, 1)

    reason_str = [

        "; ".join(r[:MAX_REASONS_PER_ROW]) if r else "" 

        for r in reasons

    ]

    out = pd.DataFrame({

        "__rule_score": scores,

        "__rule_reason": reason_str

    }, index=df.index)

    return out

