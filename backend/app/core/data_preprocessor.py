# PRODUCTION-GRADE VERSION with all critical fixes

# Based on expert feedback for commercial CFO applications

from __future__ import annotations

import re

import numpy as np

import pandas as pd

from typing import Dict, Optional, List, Tuple

import logging

logger = logging.getLogger(__name__)

# Currency tokens for detection

CURRENCY_TOKENS = ["USD", "INR", "EUR", "GBP", "AED", "AUD", "CAD", "JPY", "SGD", 

                   "€", "£", "¥", "$", "₹", "د.إ", "₩", "₪", "CHF", "CNY", "HKD"]

# Risk keywords (FIX #7: Configurable)

RISK_TERMS = r"\b(manual|adjust|reclass|journal|jv|misc|miscellaneous|write[- ]?off|suspense|contra|clearing)\b"

# ============================================================================

# COLUMN DETECTION

# ============================================================================

def _first(df: pd.DataFrame, candidates: List[str]) -> Optional[str]:

    """Find first matching column name (case-insensitive, partial match)"""

    column_map = {str(c).lower(): c for c in df.columns}

    

    for candidate in candidates:

        for col_lower, col_actual in column_map.items():

            if candidate.lower() == col_lower or candidate.lower() in col_lower:

                return col_actual

    return None

def sniff_columns(df: pd.DataFrame) -> Dict[str, Optional[str]]:

    """Auto-detect standard column names from messy input"""

    return {

        "amount": _first(df, ["amount", "net_amount", "gross_amount", "value", "amt", 

                              "line_amount", "transaction_amount", "total"]),

        "debit": _first(df, ["debit", "dr", "debit amount", "debit_amount", "dr_amount"]),

        "credit": _first(df, ["credit", "cr", "credit amount", "credit_amount", "cr_amount"]),

        "account": _first(df, ["account", "account_code", "gl", "gl_account", "gl code", 

                              "glcode", "account id", "account_name", "ledger"]),

        "date": _first(df, ["posting_date", "posting date", "date", "doc_date", 

                           "entry_date", "transaction_date", "post_date", "dt"]),

        "doc": _first(df, ["document", "document_number", "invoice", "invoice_no", 

                          "doc_number", "reference", "voucher", "id", "je_id", "je"]),

        "currency": _first(df, ["currency", "curr", "currency_code", "ccy"]),

        "desc": _first(df, ["description", "narration", "memo", "text", "particulars"]),

        "user": _first(df, ["user", "preparer", "created_by", "posted_by", "entered_by"]),

        "time": _first(df, ["time", "posting_time", "entry_time", "timestamp"]),  # FIX #4

        "vendor": _first(df, ["vendor", "supplier", "payee", "customer", "party"]),

        "department": _first(df, ["department", "dept", "cost_center", "costcenter", "cc"])

    }

# ============================================================================

# PARSERS (FIX #2: European decimal formats)

# ============================================================================

def strip_currency(value) -> Tuple[float, Optional[str]]:

    """

    Extract numeric value and currency from messy input

    FIX #2: Handles European decimal formats (€5.000,50)

    """

    if pd.isna(value):

        return np.nan, None

    

    raw = str(value)

    

    # Detect currency

    currency = next((token for token in CURRENCY_TOKENS if token in raw), None)

    

    # Handle accounting parentheses (negative)

    raw = re.sub(r"\(([^)]+)\)", r"-\1", raw)

    

    # FIX #2: European decimal format detection

    # Format: 5.000,50 (dot for thousands, comma for decimal)

    if re.search(r"\d+\.\d{3},\d{2}$", raw):

        # European format: remove dots, replace comma with dot

        raw = raw.replace('.', '').replace(',', '.')

    else:

        # Standard US/IN format: remove commas

        raw = raw.replace(',', '')

    

    # Extract numeric part

    numeric_str = re.sub(r"[^\d\.\-eE+]", "", raw).strip()

    

    if numeric_str in ("", "+", "-"):

        return np.nan, currency

    

    try:

        return float(numeric_str), currency

    except:

        return np.nan, currency

def parse_dates(series: pd.Series) -> pd.Series:

    """Parse dates with multiple format attempts"""

    # Try dayfirst=False (MM-DD-YYYY)

    result_a = pd.to_datetime(series, errors="coerce", infer_datetime_format=True, dayfirst=False)

    

    # Try dayfirst=True (DD-MM-YYYY) - common in finance

    result_b = pd.to_datetime(series, errors="coerce", infer_datetime_format=True, dayfirst=True)

    

    # Use whichever parsed more dates

    if result_b.notna().sum() > result_a.notna().sum():

        logger.info(f"   ✅ Date format: DD-MM-YYYY (parsed {result_b.notna().sum()}/{len(series)})")

        return result_b

    else:

        logger.info(f"   ✅ Date format: MM-DD-YYYY (parsed {result_a.notna().sum()}/{len(series)})")

        return result_a

def normalize_amount(df: pd.DataFrame, cols: Dict[str, Optional[str]]) -> Tuple[pd.Series, pd.Series, pd.Series]:

    """

    Create normalized amount columns

    FIX #3: Returns both signed amount (debit - credit) and magnitude

    Returns: (amount_magnitude, amount_signed, currency_detected)

    """

    if cols["amount"]:

        # Direct amount column exists

        values, currencies = zip(*df[cols["amount"]].map(strip_currency))

        values_series = pd.Series(values, index=df.index)

        return values_series, values_series, pd.Series(currencies, index=df.index)

    

    # Fallback: debit/credit columns

    # FIX #1: Use strip_currency instead of pd.to_numeric

    debit_values = pd.Series([np.nan] * len(df), index=df.index)

    credit_values = pd.Series([np.nan] * len(df), index=df.index)

    

    if cols["debit"]:

        debit_values = df[cols["debit"]].map(lambda x: strip_currency(x)[0])

    

    if cols["credit"]:

        credit_values = df[cols["credit"]].map(lambda x: strip_currency(x)[0])

    

    # FIX #3: Both signed and magnitude

    signed_amount = debit_values.fillna(0) - credit_values.fillna(0)

    magnitude = debit_values.fillna(0).abs() + credit_values.fillna(0).abs()

    

    return magnitude, signed_amount, pd.Series([None] * len(df), index=df.index)

# ============================================================================

# MAIN PIPELINE: CLEAN + FLAG

# ============================================================================

def clean_and_flag(

    df_input: pd.DataFrame,

    keep_zero: bool = False,

    materiality_abs: float = 100000.0,

    balance_tolerance: float = 0.01,

    base_currency: str = "USD",  # FIX #5: Configurable base currency

    risk_terms: str = RISK_TERMS  # FIX #7: Configurable risk terms

) -> Tuple[pd.DataFrame, Dict]:

    """

    PRODUCTION-GRADE: Clean technical issues + Flag business anomalies

    

    FIX #1: Proper currency parsing in unbalanced check

    FIX #2: European decimal format support

    FIX #3: Signed amount + magnitude

    FIX #4: Time field merging

    FIX #5: Configurable base currency

    FIX #6: Composite duplicate detection

    FIX #7: Configurable risk terms

    FIX #8: Retention for ML vs reporting

    

    Returns:

        - cleaned_df: DataFrame with technical fixes + anomaly flags

        - summary: Cleaning and flagging statistics

    """

    

    logger.info("="*80)

    logger.info("🔧 DATA PREPROCESSING: CLEAN + FLAG (PRODUCTION)")

    logger.info("="*80)

    

    df = df_input.copy()

    original_rows = len(df)

    

    # ========================================================================

    # STEP 1: COLUMN DETECTION

    # ========================================================================

    logger.info("📋 Step 1: Auto-detecting columns...")

    cols = sniff_columns(df)

    

    detected = {k: v for k, v in cols.items() if v is not None}

    logger.info(f"   ✅ Detected {len(detected)} columns: {', '.join(detected.keys())}")

    

    # ========================================================================

    # STEP 2: PARSE & NORMALIZE

    # ========================================================================

    logger.info("🔧 Step 2: Parsing and normalizing...")

    

    # Parse dates

    if cols["date"]:

        df["_parsed_date"] = parse_dates(df[cols["date"]])

        

        # FIX #4: Merge time field if exists

        if cols["time"]:

            try:

                time_series = pd.to_datetime(df[cols["time"]], errors="coerce").dt.time

                date_series = pd.to_datetime(df["_parsed_date"], errors="coerce")

                combined = pd.to_datetime(

                    date_series.dt.date.astype(str) + " " + df[cols["time"]].astype(str),

                    errors="coerce"

                )

                df["_parsed_date"] = combined

                logger.info(f"   ✅ Merged time field into dates")

            except Exception as e:

                logger.warning(f"   ⚠️  Could not merge time field: {e}")

        

        invalid_dates = df["_parsed_date"].isna().sum()

        if invalid_dates > 0:

            logger.warning(f"   ⚠️  {invalid_dates} dates could not be parsed")

    else:

        df["_parsed_date"] = pd.NaT

        logger.warning("   ⚠️  No date column detected")

    

    # FIX #3: Normalize amounts (both magnitude and signed)

    amount_magnitude, amount_signed, currency_detected = normalize_amount(df, cols)

    df["_amount_norm"] = amount_magnitude  # For outlier detection & materiality

    df["_amount_signed"] = amount_signed   # For balance analysis

    df["_currency_detected"] = currency_detected

    

    invalid_amounts = df["_amount_norm"].isna().sum()

    if invalid_amounts > 0:

        logger.warning(f"   ⚠️  {invalid_amounts} amounts could not be parsed")

    

    # Final currency column

    if cols["currency"]:

        df["_currency_final"] = df[cols["currency"]].fillna(df["_currency_detected"])

    else:

        df["_currency_final"] = df["_currency_detected"]

    

    # Ensure currency is filled with default when missing

    try:

        from .config import BASE_CURRENCY

        base = BASE_CURRENCY

    except ImportError:

        base = base_currency

    df["currency"] = df["_currency_final"].fillna(base)

    

    # Document number fallback

    if cols["doc"] is None:

        df["_doc_fallback"] = range(1, len(df) + 1)

        doc_key = "_doc_fallback"

        logger.warning("   ⚠️  No document column - using row numbers")

    else:

        doc_key = cols["doc"]

    

    # ========================================================================

    # STEP 3: EXTRACT TEMPORAL FEATURES

    # ========================================================================

    logger.info("📅 Step 3: Extracting temporal features...")

    

    df["_hour"] = pd.to_datetime(df["_parsed_date"], errors="coerce").dt.hour

    df["_day_of_week"] = pd.to_datetime(df["_parsed_date"], errors="coerce").dt.dayofweek

    df["_day_of_month"] = pd.to_datetime(df["_parsed_date"], errors="coerce").dt.day

    df["_month"] = pd.to_datetime(df["_parsed_date"], errors="coerce").dt.month

    df["_is_weekend"] = df["_day_of_week"].isin([5, 6])

    df["_is_month_end"] = df["_day_of_month"] >= 28

    

    # ========================================================================

    # STEP 4: EXTRACT TEXT FEATURES

    # ========================================================================

    logger.info("📝 Step 4: Extracting text features...")

    

    if cols["desc"]:

        desc_lower = df[cols["desc"]].astype(str).str.lower()

    else:

        desc_lower = pd.Series([""] * len(df), index=df.index)

    

    # ========================================================================

    # STEP 5: CREATE ANOMALY FLAGS

    # ========================================================================

    logger.info("🚩 Step 5: Creating anomaly flags...")

    

    # === TECHNICAL VALIDITY FLAGS ===

    df["_is_invalid_date"] = df["_parsed_date"].isna()

    df["_is_invalid_amount"] = df["_amount_norm"].isna()

    df["_is_zero_amount"] = df["_amount_norm"].eq(0)

    

    # === BUSINESS ANOMALY FLAGS ===

    

    # FIX #6: Enhanced duplicate detection (document-based + composite)

    df["_is_duplicate"] = df.duplicated(subset=[doc_key], keep=False)

    

    # Composite key fallback

    composite_cols = [c for c in [cols["account"], "_parsed_date", "_amount_norm", cols["vendor"]] 

                     if c and c in df.columns]

    

    if len(composite_cols) >= 3:

        df["_is_duplicate_composite"] = df.duplicated(subset=composite_cols, keep=False)

        df["_is_duplicate"] = df["_is_duplicate"] | df["_is_duplicate_composite"]

        logger.info(f"   ✅ Duplicate detection: document + composite ({len(composite_cols)} keys)")

    

    dup_count = df["_is_duplicate"].sum()

    if dup_count > 0:

        logger.info(f"   🚩 Duplicates: {dup_count} rows")

    

    # FIX #1: Unbalanced entries (proper currency parsing)

    if cols["debit"] and cols["credit"]:

        # Use strip_currency for proper parsing

        deb = df[cols["debit"]].map(lambda x: strip_currency(x)[0]).fillna(0.0)

        cre = df[cols["credit"]].map(lambda x: strip_currency(x)[0]).fillna(0.0)

        

        sums = df.assign(__deb=deb, __cre=cre).groupby(doc_key)[["__deb", "__cre"]].sum()

        sums["_balance_diff"] = (sums["__deb"] - sums["__cre"]).abs()

        sums["_is_unbalanced"] = sums["_balance_diff"] > balance_tolerance

        

        df = df.merge(sums[["_balance_diff", "_is_unbalanced"]], 

                     left_on=doc_key, right_index=True, how="left")

        

        unbalanced_count = df["_is_unbalanced"].sum()

        if unbalanced_count > 0:

            logger.info(f"   🚩 Unbalanced entries: {unbalanced_count} rows")

    else:

        df["_balance_diff"] = np.nan

        df["_is_unbalanced"] = False

    

    # Negative debit/credit

    if cols["debit"]:

        df["_is_negative_debit"] = df[cols["debit"]].map(lambda x: strip_currency(x)[0]).lt(0)

        neg_debit_count = df["_is_negative_debit"].sum()

        if neg_debit_count > 0:

            logger.info(f"   🚩 Negative debits: {neg_debit_count} rows")

    else:

        df["_is_negative_debit"] = False

    

    if cols["credit"]:

        df["_is_negative_credit"] = df[cols["credit"]].map(lambda x: strip_currency(x)[0]).lt(0)

        neg_credit_count = df["_is_negative_credit"].sum()

        if neg_credit_count > 0:

            logger.info(f"   🚩 Negative credits: {neg_credit_count} rows")

    else:

        df["_is_negative_credit"] = False

    

    # Manual entries

    df["_is_manual_entry"] = desc_lower.str.contains(

        r"\b(manual|adjust|reclass|journal|jv)\b", regex=True, na=False

    )

    manual_count = df["_is_manual_entry"].sum()

    if manual_count > 0:

        logger.info(f"   🚩 Manual entries: {manual_count} rows")

    

    # Reversal entries

    df["_is_reversal_entry"] = desc_lower.str.contains(

        r"\b(reversal|reverse|rvsl|rev)\b", regex=True, na=False

    )

    reversal_count = df["_is_reversal_entry"].sum()

    if reversal_count > 0:

        logger.info(f"   🚩 Reversal entries: {reversal_count} rows")

    

    # After-hours postings

    df["_is_afterhours"] = df["_hour"].fillna(12).astype(int).isin(

        list(range(0, 6)) + list(range(22, 24))

    )

    afterhours_count = df["_is_afterhours"].sum()

    if afterhours_count > 0:

        logger.info(f"   🚩 After-hours entries: {afterhours_count} rows")

    

    # Round amounts

    df["_is_round_amount"] = (df["_amount_norm"].abs() % 1000).fillna(1).eq(0)

    round_count = df["_is_round_amount"].sum()

    if round_count > 0:

        logger.info(f"   🚩 Round amounts: {round_count} rows")

    

    # Large amounts (materiality)

    df["_is_large_amount"] = df["_amount_norm"].abs() >= materiality_abs

    large_count = df["_is_large_amount"].sum()

    if large_count > 0:

        logger.info(f"   🚩 Large amounts (≥{materiality_abs:,.0f}): {large_count} rows")

    

    # FIX #5: Foreign currency (configurable base)

    if cols["currency"]:

        df["_is_foreign_currency"] = df["_currency_final"].astype(str).str.upper().ne(base_currency.upper())

        foreign_count = df["_is_foreign_currency"].sum()

        if foreign_count > 0:

            logger.info(f"   🚩 Foreign currency (non-{base_currency}): {foreign_count} rows")

    else:

        df["_is_foreign_currency"] = False

    

    # FIX #7: Keyword matches (configurable)

    df["_is_keyword_match"] = desc_lower.str.contains(risk_terms, regex=True, na=False)

    keyword_count = df["_is_keyword_match"].sum()

    if keyword_count > 0:

        logger.info(f"   🚩 Keyword matches: {keyword_count} rows")

    

    # ========================================================================

    # STEP 6: RETENTION DECISION

    # ========================================================================

    logger.info("✂️  Step 6: Determining retention...")

    

    # FIX #8: Retain for ML (only technical invalids excluded)

    retain_mask = (

        (~df["_is_invalid_date"]) & 

        (~df["_is_invalid_amount"]) & 

        (keep_zero | ~df["_is_zero_amount"])

    )

    

    df["__retain_for_ml"] = retain_mask

    

    retained_rows = retain_mask.sum()

    dropped_rows = original_rows - retained_rows

    

    logger.info(f"   ✅ Retained: {retained_rows} rows ({retained_rows/original_rows*100:.1f}%)")

    if dropped_rows > 0:

        logger.info(f"   ❌ Dropped: {dropped_rows} rows ({dropped_rows/original_rows*100:.1f}%)")

        logger.info(f"      - Invalid dates: {df['_is_invalid_date'].sum()}")

        logger.info(f"      - Invalid amounts: {df['_is_invalid_amount'].sum()}")

        if not keep_zero:

            logger.info(f"      - Zero amounts: {df['_is_zero_amount'].sum()}")

    

    # ========================================================================

    # STEP 7: CREATE CLEANED COLUMNS

    # ========================================================================

    logger.info("📦 Step 7: Creating cleaned columns...")

    

    df["date"] = df["_parsed_date"]

    df["amount"] = df["_amount_norm"]  # Magnitude for outlier detection

    df["amount_signed"] = df["_amount_signed"]  # Signed for balance

    # Currency already set above with default, but ensure it's here too
    if "currency" not in df.columns:
        try:
            from .config import BASE_CURRENCY
            base = BASE_CURRENCY
        except ImportError:
            base = base_currency
        df["currency"] = df["_currency_final"].fillna(base)

    

    # ========================================================================

    # STEP 8: GENERATE SUMMARY REPORT

    # ========================================================================

    

    anomaly_flags = [

        "_is_duplicate", "_is_unbalanced", "_is_negative_debit", "_is_negative_credit",

        "_is_manual_entry", "_is_reversal_entry", "_is_afterhours", "_is_round_amount",

        "_is_large_amount", "_is_foreign_currency", "_is_keyword_match"

    ]

    

    total_anomaly_flags = df[anomaly_flags].sum().sum()

    rows_with_any_flag = (df[anomaly_flags].sum(axis=1) > 0).sum()

    

    summary = {

        "uploaded_rows": int(original_rows),

        "retained_rows": int(retained_rows),

        "dropped_rows": int(dropped_rows),

        "retention_rate_pct": round(100 * retained_rows / original_rows, 2),

        

        "technical_issues": {

            "invalid_dates": int(df["_is_invalid_date"].sum()),

            "invalid_amounts": int(df["_is_invalid_amount"].sum()),

            "zero_amounts": int(df["_is_zero_amount"].sum())

        },

        

        "anomaly_flags": {

            "duplicates": int(df["_is_duplicate"].sum()),

            "unbalanced": int(df["_is_unbalanced"].sum()),

            "negative_debit": int(df["_is_negative_debit"].sum()),

            "negative_credit": int(df["_is_negative_credit"].sum()),

            "manual_entries": int(df["_is_manual_entry"].sum()),

            "reversal_entries": int(df["_is_reversal_entry"].sum()),

            "afterhours": int(df["_is_afterhours"].sum()),

            "round_amounts": int(df["_is_round_amount"].sum()),

            "large_amounts": int(df["_is_large_amount"].sum()),

            "foreign_currency": int(df["_is_foreign_currency"].sum()),

            "keyword_matches": int(df["_is_keyword_match"].sum())

        },

        

        "anomaly_summary": {

            "total_flags": int(total_anomaly_flags),

            "rows_with_flags": int(rows_with_any_flag),

            "flag_rate_pct": round(100 * rows_with_any_flag / retained_rows, 2) if retained_rows > 0 else 0

        },

        

        "columns_detected": cols

    }

    

    logger.info("="*80)

    logger.info("✅ PREPROCESSING COMPLETE")

    logger.info(f"   Rows retained: {retained_rows}/{original_rows} ({summary['retention_rate_pct']}%)")

    logger.info(f"   Rows with anomaly flags: {rows_with_any_flag} ({summary['anomaly_summary']['flag_rate_pct']}%)")

    logger.info("="*80)

    

    return df, summary
