# Converts _is_* flags into __anomaly_score and __anomaly_reason
# For Results tab display

import pandas as pd

from typing import Dict, List

# Configurable risk weights (0-100 scale)

RISK_WEIGHTS = {

    "_is_duplicate": 25,           # HIGH: Duplicate invoices

    "_is_unbalanced": 30,          # CRITICAL: Debit ≠ Credit

    "_is_negative_debit": 20,      # HIGH: Invalid sign

    "_is_negative_credit": 20,     # HIGH: Invalid sign

    "_is_manual_entry": 15,        # MEDIUM: Process weakness

    "_is_reversal_entry": 10,      # MEDIUM: Inefficiency indicator

    "_is_afterhours": 15,          # MEDIUM: Suspicious timing

    "_is_round_amount": 10,        # LOW: Potential manipulation

    "_is_large_amount": 20,        # HIGH: Materiality

    "_is_foreign_currency": 5,     # LOW: FX risk

    "_is_keyword_match": 15,       # MEDIUM: Risky descriptions

}

# Human-readable reasons

RISK_REASONS = {

    "_is_duplicate": "Duplicate document/invoice",

    "_is_unbalanced": "Unbalanced entry (debit ≠ credit)",

    "_is_negative_debit": "Negative debit value",

    "_is_negative_credit": "Negative credit value",

    "_is_manual_entry": "Manual posting/adjustment",

    "_is_reversal_entry": "Reversal/correction entry",

    "_is_afterhours": "Posted outside office hours",

    "_is_round_amount": "Suspiciously round amount",

    "_is_large_amount": "Material amount (exceeds threshold)",

    "_is_foreign_currency": "Foreign currency transaction",

    "_is_keyword_match": "Risky keywords in description",

}

def combine_flags_to_score(

    df: pd.DataFrame,

    weights: Dict[str, int] = RISK_WEIGHTS,

    reasons: Dict[str, str] = RISK_REASONS

) -> pd.DataFrame:

    """

    Convert _is_* flags into __anomaly_score (0-100) and __anomaly_reason (text)

    

    Args:

        df: DataFrame with _is_* flag columns

        weights: Dict mapping flag names to weights (0-100)

        reasons: Dict mapping flag names to human-readable reasons

    

    Returns:

        DataFrame with added columns:

        - __anomaly_score: 0-100 risk score

        - __anomaly_reason: Semicolon-separated reasons

        - __risk_level: CRITICAL/HIGH/MEDIUM/LOW

    """

    

    # Initialize score and reasons

    df["__anomaly_score"] = 0

    df["__anomaly_reasons_list"] = [[] for _ in range(len(df))]

    

    # Apply weights for each flag

    for flag, weight in weights.items():

        if flag in df.columns:

            # Add weight if flag is True

            df.loc[df[flag] == True, "__anomaly_score"] += weight

            

            # Append reason if flag is True

            for idx in df[df[flag] == True].index:

                df.at[idx, "__anomaly_reasons_list"].append(reasons.get(flag, flag))

    

    # Cap score at 100

    df["__anomaly_score"] = df["__anomaly_score"].clip(upper=100)

    

    # Convert reasons list to string

    df["__anomaly_reason"] = df["__anomaly_reasons_list"].apply(

        lambda x: "; ".join(x) if x else ""

    )

    

    # Drop temporary list column

    df = df.drop(columns=["__anomaly_reasons_list"])

    

    # Assign risk levels based on score

    df["__risk_level"] = pd.cut(

        df["__anomaly_score"],

        bins=[-1, 0, 30, 60, 80, 100],

        labels=["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]

    )

    

    # Mark as anomaly if score > 0

    df["__is_anomaly"] = df["__anomaly_score"] > 0

    

    return df

def get_risk_summary(df: pd.DataFrame) -> Dict:

    """

    Generate summary statistics for Results tab

    

    Returns:

        Dict with counts by risk level and top anomaly types

    """

    

    # Count by risk level

    risk_level_counts = df["__risk_level"].value_counts().to_dict()

    

    # Count by anomaly type (which flags are most common)

    flag_counts = {}

    for flag, reason in RISK_REASONS.items():

        if flag in df.columns:

            count = df[flag].sum()

            if count > 0:

                flag_counts[reason] = int(count)

    

    # Sort by count

    flag_counts = dict(sorted(flag_counts.items(), key=lambda x: x[1], reverse=True))

    

    # Get top anomalies (highest scores)

    top_anomalies = df.nlargest(10, "__anomaly_score")[[

        "date", "amount", "__anomaly_score", "__risk_level", "__anomaly_reason"

    ]].to_dict(orient="records")

    

    return {

        "total_rows": len(df),

        "anomalies_detected": int(df["__is_anomaly"].sum()),

        "anomaly_rate_pct": round(df["__is_anomaly"].sum() / len(df) * 100, 2),

        "risk_level_counts": {k: int(v) for k, v in risk_level_counts.items()},

        "top_anomaly_types": flag_counts,

        "top_10_anomalies": top_anomalies

    }

def export_anomalies_only(df: pd.DataFrame, filename: str = "anomalies.csv") -> str:

    """

    Export only rows with anomalies (score > 0)

    

    Returns:

        Filename of exported file

    """

    anomalies = df[df["__is_anomaly"] == True].copy()

    

    # Select key columns

    export_cols = [

        "date", "amount", "currency", 

        "__anomaly_score", "__risk_level", "__anomaly_reason"

    ]

    

    # Add original columns that exist

    for col in df.columns:

        if not col.startswith("_") and col not in export_cols:

            export_cols.insert(0, col)

    

    # Filter to available columns

    available_cols = [col for col in export_cols if col in anomalies.columns]

    

    anomalies[available_cols].to_csv(filename, index=False)

    

    return filename

# ============================================================================

# EXAMPLE USAGE

# ============================================================================

if __name__ == "__main__":

    # Example: After preprocessing

    from app.core.data_preprocessor import clean_and_flag

    import pandas as pd

    

    # Load data

    df = pd.read_csv("journal_entries.csv")

    

    # Step 1: Clean + Flag

    cleaned_df, summary = clean_and_flag(df)

    

    # Step 2: Combine flags into scores

    scored_df = combine_flags_to_score(cleaned_df)

    

    # Step 3: Get summary for UI

    risk_summary = get_risk_summary(scored_df)

    

    print(f"Total anomalies: {risk_summary['anomalies_detected']}")

    print(f"Anomaly rate: {risk_summary['anomaly_rate_pct']}%")

    print(f"\nRisk levels:")

    for level, count in risk_summary['risk_level_counts'].items():

        print(f"  {level}: {count}")

    

    # Step 4: Export anomalies

    export_anomalies_only(scored_df, "high_risk_entries.csv")
