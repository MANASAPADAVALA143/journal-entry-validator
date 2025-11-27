# app/core/config.py

from __future__ import annotations

# ---- Base currency for weekend/month-end + materiality logic

BASE_CURRENCY = "USD"  # change to "INR" etc.

# ---- Materiality per currency (absolute threshold)

MATERIALITY_ABS = {

    "USD": 10000.0,

    "INR": 500000.0,

    "EUR": 9000.0,

    "GBP": 8000.0,

    "AED": 40000.0,

}

# ---- Round-number thresholds per currency (ignore tiny round txns)

ROUND_MIN = {

    "USD": 2000.0,

    "INR": 100000.0,

    "EUR": 2000.0,

    "GBP": 2000.0,

    "AED": 8000.0,

}

# ---- Weekend flag min amount (context only below this)

WEEKEND_MIN = {

    "USD": 10000.0,

    "INR": 500000.0,

    "EUR": 10000.0,

    "GBP": 10000.0,

    "AED": 40000.0,

}

# ---- Month-end flag min amount (context only below this)

MONTHEND_MIN = {

    "USD": 10000.0,

    "INR": 500000.0,

    "EUR": 10000.0,

    "GBP": 10000.0,

    "AED": 40000.0,

}

# ---- Scoring weights (0–1). Context items are low; core risks are high.

RULE_WEIGHTS = {

    "_is_duplicate":         0.35,

    "_is_unbalanced":        0.40,

    "_is_negative_debit":    0.20,

    "_is_negative_credit":   0.20,

    "_is_manual_entry":      0.15,

    "_is_reversal_entry":    0.15,

    "_is_afterhours":        0.10,

    "_is_round_amount":      0.15,  # applied only if amount ≥ ROUND_MIN[currency]

    "_is_large_amount":      0.20,  # applied only if amount ≥ MATERIALITY_ABS[currency]

    "_is_foreign_currency":  0.10,  # only if currency != BASE_CURRENCY

    "_is_keyword_match":     0.20,

    "_is_weekend":           0.08,  # applied only if amount ≥ WEEKEND_MIN[currency]

    "_is_month_end":         0.08,  # applied only if amount ≥ MONTHEND_MIN[currency]

}

# ---- Score fusion weights

ML_WEIGHT   = 0.50  # IsolationForest/LOF/OCSVM ensemble (normalized 0–1)

RULE_WEIGHT = 0.50  # Rule score (0–1). Keep 0.5/0.5 unless you have labels.

# ---- ML contamination (controls anomaly %)

ML_CONTAMINATION = 0.10  # set 0.08–0.12 typically

# ---- Debit/credit balancing tolerance (in absolute currency units)

BALANCE_TOLERANCE = {

    "USD": 1.00,

    "INR": 1.00,     # set to 1 if your inputs are rounded

    "EUR": 1.00,

    "GBP": 1.00,

    "AED": 1.00,

}

# ---- Reason formatting (UI polish)

MAX_REASONS_PER_ROW = 3


