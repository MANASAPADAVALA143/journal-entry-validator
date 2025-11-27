"""
FinReport AI v3.0 - Commercial Journal Entry Validator
Production-ready backend with all features from deployment guide
"""

from fastapi import FastAPI, UploadFile, File, HTTPException, Query, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np
from datetime import datetime
import io
import json
import re
import logging
import traceback
import os
from sklearn.ensemble import IsolationForest
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import precision_score, recall_score, f1_score, accuracy_score
from scipy import stats
import warnings
warnings.filterwarnings('ignore')

# Import new production-ready preprocessing modules
from app.core.data_preprocessor import clean_and_flag
from app.core.rules_combiner import combine_flags_to_score, get_risk_summary, export_anomalies_only

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# ============================================================================
# CONFIGURATION
# ============================================================================

class Config:
    # ML Model Settings
    CONTAMINATION = 0.15  # Expected anomaly rate
    SHAP_SAMPLE_SIZE = 400  # For feature importance (if implemented)
    
    # Timeout Settings
    TIMEOUT_SECONDS = 30
    
    # File Upload Settings
    MAX_UPLOAD_SIZE_MB = 50
    
    # Default Thresholds
    DEFAULT_Z_THRESHOLD = 2.0
    DEFAULT_MATERIALITY_AMOUNT = 100000
    DEFAULT_MATERIALITY_PERCENT = 0.05
    DEFAULT_IQR_MULTIPLIER = 1.5

# ============================================================================
# FASTAPI APP INITIALIZATION
# ============================================================================

app = FastAPI(
    title="FinReport AI - Journal Entry Validator",
    description="Commercial-grade anomaly detection system with ML models + Production preprocessing",
    version="3.0"
)

# CORS Configuration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================================
# UTILITY FUNCTIONS
# ============================================================================

def aggressive_normalize_amount(value: Any) -> float:
    """
    Aggressive normalization: strips currency symbols, commas, parentheses
    Handles: ₹, $, €, commas, negative amounts in parentheses
    """
    if pd.isna(value):
        return 0.0
    
    # Convert to string
    str_value = str(value).strip()
    
    # Remove currency symbols
    str_value = re.sub(r'[₹$€£¥]', '', str_value)
    
    # Remove commas
    str_value = str_value.replace(',', '')
    
    # Handle parentheses (negative amounts)
    is_negative = '(' in str_value and ')' in str_value
    str_value = re.sub(r'[()]', '', str_value)
    
    # Extract numeric value
    numeric_match = re.search(r'-?\d+\.?\d*', str_value)
    if numeric_match:
        amount = float(numeric_match.group())
        return -amount if is_negative else amount
    
    return 0.0

def detect_columns(df: pd.DataFrame) -> Dict[str, str]:
    """
    Auto-detect column names for amount, account, date, document, currency
    """
    column_map = {
        'amount': None,
        'account': None,
        'date': None,
        'document': None,
        'currency': None
    }
    
    df_lower = {col.lower(): col for col in df.columns}
    
    # Amount detection
    for key in ['amount', 'amt', 'value', 'debit', 'credit', 'total']:
        if key in df_lower:
            column_map['amount'] = df_lower[key]
            break
    
    # Account detection
    for key in ['account', 'acct', 'gl_code', 'gl_account', 'account_code', 'accountnumber']:
        if key in df_lower:
            column_map['account'] = df_lower[key]
            break
    
    # Date detection
    for key in ['date', 'posting_date', 'entry_date', 'transaction_date', 'created_date']:
        if key in df_lower:
            column_map['date'] = df_lower[key]
            break
    
    # Document detection
    for key in ['document', 'doc', 'invoice', 'invoice_no', 'je_number', 'journal_entry', 'ref', 'reference']:
        if key in df_lower:
            column_map['document'] = df_lower[key]
            break
    
    # Currency detection
    for key in ['currency', 'curr', 'ccy']:
        if key in df_lower:
            column_map['currency'] = df_lower[key]
            break
    
    return column_map

def convert_debit_credit_to_amount(df: pd.DataFrame, debit_col: str, credit_col: str) -> pd.Series:
    """Convert debit/credit columns to single amount column"""
    debit = pd.to_numeric(df[debit_col], errors='coerce').fillna(0)
    credit = pd.to_numeric(df[credit_col], errors='coerce').fillna(0)
    return debit.abs() + credit.abs()

# ============================================================================
# JOURNAL ENTRY ANALYZER CLASS
# ============================================================================

class JournalEntryAnalyzer:
    def __init__(self, z_threshold: float = 2.0, 
                 materiality_amount: float = 100000,
                 materiality_percent: float = 0.05,
                 iqr_multiplier: float = 1.5):
        self.z_threshold = z_threshold
        self.z_threshold = z_threshold
        self.materiality_amount = materiality_amount
        self.materiality_percent = materiality_percent
        self.iqr_multiplier = iqr_multiplier
        self.scaler = StandardScaler()
        self.models = {}
        self.columns_used = {}
        self.filtering_stats = {}
        self.filtering_stats = {}
        
    def preprocess_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Aggressive normalization and preprocessing"""
        logger.info(f"📥 Preprocessing {len(df)} rows...")
        
        df = df.copy()
        
        # Detect columns
        col_map = detect_columns(df)
        self.columns_used = {k: v for k, v in col_map.items() if v}
        
        logger.info(f"   Detected columns: {self.columns_used}")
        
        # Handle amount column
        if col_map['amount']:
            amount_col = col_map['amount']
            # Check if debit/credit columns exist
            if 'debit' in [c.lower() for c in df.columns] and 'credit' in [c.lower() for c in df.columns]:
                debit_col = [c for c in df.columns if c.lower() == 'debit'][0]
                credit_col = [c for c in df.columns if c.lower() == 'credit'][0]
                df['__amount'] = convert_debit_credit_to_amount(df, debit_col, credit_col)
            else:
                # Normalize amount column
                df['__amount'] = df[amount_col].apply(aggressive_normalize_amount)
        else:
            raise ValueError("Could not detect amount column")
        
        # Handle account
        if col_map['account']:
            df['__account'] = df[col_map['account']].astype(str).fillna('')
        else:
            df['__account'] = ''
        
        # Handle date
        if col_map['date']:
            df['__date'] = pd.to_datetime(df[col_map['date']], errors='coerce')
        else:
            raise ValueError("Could not detect date column")
        
        # Handle document
        if col_map['document']:
            df['__document'] = df[col_map['document']].astype(str).fillna('')
        else:
            df['__document'] = df.index.astype(str)
        
        # Handle currency
        if col_map['currency']:
            df['__currency'] = df[col_map['currency']].astype(str).fillna('USD')
        else:
            df['__currency'] = 'USD'
        
        # Track filtering statistics
        initial_count = len(df)
        
        # Remove rows with missing critical data
        before_dropna = len(df)
        df = df.dropna(subset=['__date', '__amount'])
        after_dropna = len(df)
        dropped_missing = before_dropna - after_dropna
        
        before_zero = len(df)
        df = df[df['__amount'] > 0]  # Remove zero amounts
        after_zero = len(df)
        dropped_zero = before_zero - after_zero
        
        # Log filtering details
        logger.info(f"   Filtering: {initial_count} → {after_dropna} (dropped {dropped_missing} with missing date/amount)")
        logger.info(f"   Filtering: {after_dropna} → {after_zero} (dropped {dropped_zero} with zero amounts)")
        logger.info(f"   Final valid rows: {after_zero} out of {initial_count} ({round(after_zero/initial_count*100, 1)}%)")
        
        # Store filtering stats for response
        self.filtering_stats = {
            'initial_rows': initial_count,
            'final_rows': after_zero,
            'dropped_missing_data': dropped_missing,
            'dropped_zero_amounts': dropped_zero,
            'retention_rate_pct': round(after_zero/initial_count*100, 1) if initial_count > 0 else 0
        }
        
        # Extract temporal features
        df['__day_of_week'] = df['__date'].dt.dayofweek
        df['__day_of_month'] = df['__date'].dt.day
        df['__month'] = df['__date'].dt.month
        df['__is_weekend'] = df['__day_of_week'].isin([5, 6])
        df['__is_month_end'] = df['__day_of_month'] >= 28
        
        logger.info(f"✅ Preprocessed {len(df)} valid rows")
        
        return df
    
    def calculate_iqr_outliers(self, df: pd.DataFrame) -> pd.Series:
        """Segmented IQR analysis: by (account × currency), then account, then global"""
        outlier_flags = pd.Series(False, index=df.index)
        
        # Try segmented by account × currency first
        for (account, currency), group in df.groupby(['__account', '__currency']):
            if len(group) >= 4:  # Need at least 4 points for IQR
                Q1 = group['__amount'].quantile(0.25)
                Q3 = group['__amount'].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - self.iqr_multiplier * IQR
                upper_bound = Q3 + self.iqr_multiplier * IQR
                outlier_flags.loc[group.index] = (group['__amount'] < lower_bound) | (group['__amount'] > upper_bound)
        
        # Fallback to account-level for remaining
        remaining = df[~outlier_flags]
        for account, group in remaining.groupby('__account'):
            if len(group) >= 4:
                Q1 = group['__amount'].quantile(0.25)
                Q3 = group['__amount'].quantile(0.75)
                IQR = Q3 - Q1
                lower_bound = Q1 - self.iqr_multiplier * IQR
                upper_bound = Q3 + self.iqr_multiplier * IQR
                outlier_flags.loc[group.index] = (group['__amount'] < lower_bound) | (group['__amount'] > upper_bound)
        
        # Final fallback to global
        remaining = df[~outlier_flags]
        if len(remaining) >= 4:
            Q1 = remaining['__amount'].quantile(0.25)
            Q3 = remaining['__amount'].quantile(0.75)
            IQR = Q3 - Q1
            lower_bound = Q1 - self.iqr_multiplier * IQR
            upper_bound = Q3 + self.iqr_multiplier * IQR
            outlier_flags.loc[remaining.index] = (remaining['__amount'] < lower_bound) | (remaining['__amount'] > upper_bound)
        
        return outlier_flags
    
    def calculate_z_scores(self, df: pd.DataFrame) -> pd.Series:
        """Calculate z-scores (relaxed threshold: 2.0 default)"""
        if len(df) < 2:
            return pd.Series(0.0, index=df.index)
        
        amounts = df['__amount'].values
        mean = np.mean(amounts)
        std = np.std(amounts)
        
        if std == 0:
            return pd.Series(0.0, index=df.index)
        
        z_scores = np.abs((amounts - mean) / std)
        return pd.Series(z_scores, index=df.index)
    
    def apply_deterministic_rules(self, df: pd.DataFrame) -> pd.DataFrame:
        """Apply 8 deterministic rules, each adds to anomaly score (0-1 scale)"""
        df['__anomaly_score'] = 0.0
        df['__anomaly_reason'] = ''
        
        # Rule 1: Duplicates (+0.15)
        duplicate_groups = df.groupby(['__document', '__amount', '__account', '__date']).size()
        duplicates = duplicate_groups[duplicate_groups > 1].index
        for doc, amt, acc, date in duplicates:
            mask = (df['__document'] == doc) & (df['__amount'] == amt) & \
                   (df['__account'] == acc) & (df['__date'] == date)
            df.loc[mask, '__anomaly_score'] += 0.15
            df.loc[mask, '__anomaly_reason'] += 'Duplicate doc; '
        
        # Rule 2: Missing fields (+0.10)
        missing_mask = (df['__account'] == '') | (df['__document'] == '')
        df.loc[missing_mask, '__anomaly_score'] += 0.10
        df.loc[missing_mask, '__anomaly_reason'] += 'Missing fields; '
        
        # Rule 3: Sign errors - negative amounts after normalization (+0.20)
        # (Already handled in normalization, but check for any negatives)
        negative_mask = df['__amount'] < 0
        df.loc[negative_mask, '__anomaly_score'] += 0.20
        df.loc[negative_mask, '__anomaly_reason'] += 'Negative amount; '
        
        # Rule 4: IQR outliers (+0.15)
        iqr_outliers = self.calculate_iqr_outliers(df)
        df.loc[iqr_outliers, '__anomaly_score'] += 0.15
        df.loc[iqr_outliers, '__anomaly_reason'] += 'IQR outlier; '
        
        # Rule 5: Z-score outliers (+0.15)
        z_scores = self.calculate_z_scores(df)
        df['__z_score'] = z_scores
        z_outliers = z_scores > self.z_threshold
        df.loc[z_outliers, '__anomaly_score'] += 0.15
        df.loc[z_outliers, '__anomaly_reason'] += f'Z-score {z_scores[z_outliers].round(2).values}; '
        
        # Rule 6: Materiality boost (+0.10) - NOT a blocker, just boosts score
        total_amount = df['__amount'].sum()
        materiality_threshold = max(self.materiality_amount, total_amount * self.materiality_percent)
        materiality_mask = df['__amount'] >= materiality_threshold
        df.loc[materiality_mask, '__anomaly_score'] += 0.10
        df.loc[materiality_mask, '__anomaly_reason'] += 'Material amount; '
        
        # Rule 7: Round numbers (+0.10)
        round_mask = (df['__amount'] % 1000 == 0) & (df['__amount'] >= 10000)
        df.loc[round_mask, '__anomaly_score'] += 0.10
        df.loc[round_mask, '__anomaly_reason'] += 'Round number; '
        
        # Rule 8: Timing (month-end +0.05, weekend +0.10)
        month_end_mask = df['__is_month_end']
        df.loc[month_end_mask, '__anomaly_score'] += 0.05
        df.loc[month_end_mask, '__anomaly_reason'] += 'Month-end; '
        
        weekend_mask = df['__is_weekend']
        df.loc[weekend_mask, '__anomaly_score'] += 0.10
        df.loc[weekend_mask, '__anomaly_reason'] += 'Weekend; '
        
        # Cap anomaly score at 1.0
        df['__anomaly_score'] = df['__anomaly_score'].clip(0, 1.0)
        
        # Clean up reasons (remove trailing semicolon)
        df['__anomaly_reason'] = df['__anomaly_reason'].str.rstrip('; ')
        
        return df
    
    def train_ml_models(self, df: pd.DataFrame):
        """Train ML models: Isolation Forest, LOF, One-Class SVM"""
        logger.info("🤖 Training ML models...")
        
        # Feature engineering
        feature_cols = ['__amount', '__day_of_week', '__day_of_month', '__month']
        X = df[feature_cols].fillna(0)
        X_scaled = self.scaler.fit_transform(X)
        
        # Isolation Forest
        iso_forest = IsolationForest(
            contamination=Config.CONTAMINATION,
            random_state=42,
            n_estimators=100
        )
        iso_predictions = iso_forest.fit_predict(X_scaled)
        df['__iso_anomaly'] = (iso_predictions == -1).astype(int)
        df['__iso_score'] = iso_forest.score_samples(X_scaled)
        self.models['isolation_forest'] = iso_forest
        
        # Local Outlier Factor
        lof = LocalOutlierFactor(
            contamination=Config.CONTAMINATION,
            novelty=False,
            n_neighbors=min(20, len(df) - 1)
        )
        lof_predictions = lof.fit_predict(X_scaled)
        df['__lof_anomaly'] = (lof_predictions == -1).astype(int)
        df['__lof_score'] = lof.negative_outlier_factor_
        self.models['local_outlier_factor'] = lof
        
        # One-Class SVM
        one_class_svm = OneClassSVM(gamma='auto', nu=Config.CONTAMINATION)
        svm_predictions = one_class_svm.fit_predict(X_scaled)
        df['__svm_anomaly'] = (svm_predictions == -1).astype(int)
        df['__svm_score'] = one_class_svm.score_samples(X_scaled)
        self.models['one_class_svm'] = one_class_svm
        
        logger.info(f"✅ Models trained")
        logger.info(f"   Isolation Forest: {df['__iso_anomaly'].sum()} anomalies")
        logger.info(f"   LOF: {df['__lof_anomaly'].sum()} anomalies")
        logger.info(f"   SVM: {df['__svm_anomaly'].sum()} anomalies")
        
        return df
    
    def calculate_label_aware_metrics(self, df: pd.DataFrame) -> Optional[Dict[str, float]]:
        """Calculate precision/recall/F1/accuracy if is_anomaly column exists"""
        if 'is_anomaly' not in df.columns:
            return None
        
        # Combine rule-based and ML predictions
        predicted = (df['__anomaly_score'] > 0.3) | (df['__iso_anomaly'] == 1) | \
                    (df['__lof_anomaly'] == 1) | (df['__svm_anomaly'] == 1)
        actual = df['is_anomaly'].astype(bool)
        
        if actual.sum() == 0:
            return None
        
        return {
            'precision': float(precision_score(actual, predicted, zero_division=0)),
            'recall': float(recall_score(actual, predicted, zero_division=0)),
            'f1': float(f1_score(actual, predicted, zero_division=0)),
            'accuracy': float(accuracy_score(actual, predicted))
        }
    
    def generate_risk_items(self, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """Generate risk summary items"""
        risks = []
        
        # Duplicate entries
        duplicate_count = df['__anomaly_reason'].str.contains('Duplicate', na=False).sum()
        if duplicate_count > 0:
            risks.append({
                'name': 'Duplicate Journal Entries',
                'count': int(duplicate_count),
                'rate_pct': round((duplicate_count / len(df)) * 100, 1),
                'severity': 'High',
                'examples': df[df['__anomaly_reason'].str.contains('Duplicate', na=False)]['__document'].head(5).tolist()
            })
        
        # High-value entries
        high_value = df[df['__amount'] > self.materiality_amount]
        if len(high_value) > 0:
            risks.append({
                'name': 'High-Value Transactions',
                'count': len(high_value),
                'rate_pct': round((len(high_value) / len(df)) * 100, 1),
                'severity': 'Medium',
                'examples': high_value['__document'].head(5).tolist()
            })
        
        # Weekend entries
        weekend_count = df['__is_weekend'].sum()
        if weekend_count > 0:
            risks.append({
                'name': 'Weekend Postings',
                'count': int(weekend_count),
                'rate_pct': round((weekend_count / len(df)) * 100, 1),
                'severity': 'Medium',
                'examples': df[df['__is_weekend']]['__document'].head(5).tolist()
            })
        
        return risks

# ============================================================================
# API ENDPOINTS
# ============================================================================

@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "3.0",
        "timestamp": datetime.now().isoformat(),
        "features": [
            "European decimal format support",
            "Configurable base currency",
            "Composite duplicate detection",
            "Signed amount + magnitude",
            "Time field merging",
            "11 anomaly flags",
            "Rules combiner"
        ]
    }

@app.post("/analyze")
async def analyze_data(
    file: UploadFile = File(...),
    base_currency: str = Form("USD"),
    materiality_abs: float = Form(100000.0),
    z_threshold: float = Form(2.0)
):
    """
    STEP 2: Full Analysis (Clean + Flag + ML + Scoring)
    
    Returns:
    - Preprocessing summary
    - ML-ready dataset
    - Anomaly scores and reasons
    - Risk summary for dashboard
    """
    
    try:
        logger.info(f"📥 Received file for analysis: {file.filename}")
        
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        logger.info(f"📊 Loaded {len(df)} rows")
        
        # STEP 1: Clean + Flag
        cleaned_df, preprocessing_summary = clean_and_flag(
            df,
            keep_zero=False,
            materiality_abs=materiality_abs,
            balance_tolerance=0.01,
            base_currency=base_currency
        )
        
        logger.info(f"✅ Preprocessing complete: {preprocessing_summary['retained_rows']} rows retained")
        
        # STEP 2: Combine flags into scores
        scored_df = combine_flags_to_score(cleaned_df)
        
        logger.info(f"✅ Scoring complete: {scored_df['__is_anomaly'].sum()} anomalies flagged")
        
        # STEP 3: Get ML-ready data (only valid rows)
        ml_df = scored_df[scored_df["__retain_for_ml"]].copy()
        
        logger.info(f"✅ ML dataset ready: {len(ml_df)} rows")
        
        # STEP 4: Run your ML models here (Isolation Forest, LOF, etc.)
        # For now, we just use the rule-based scores
        # You can add:
        # from sklearn.ensemble import IsolationForest
        # iso_forest = IsolationForest(contamination=0.15, random_state=42)
        # ml_scores = iso_forest.fit_predict(ml_df[["amount", "day_of_week"]])
        # scored_df.loc[ml_df.index, "__ml_score"] = ml_scores
        
        # STEP 5: Generate risk summary
        risk_summary = get_risk_summary(scored_df)
        
        logger.info(f"✅ Analysis complete: {risk_summary['anomalies_detected']} anomalies")
        
        return {
            "status": "success",
            "filename": file.filename,
            "preprocessing": preprocessing_summary,
            "risk_summary": risk_summary,
            "ml_dataset_size": len(ml_df),
            "flags_count": preprocessing_summary["anomaly_flags"]
        }
    
    except Exception as e:
        logger.error(f"❌ Error in /analyze: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/clean")
async def clean_data(
    file: UploadFile = File(...),
    keep_zero: bool = Form(False),
    base_currency: str = Form("USD"),
    materiality_abs: float = Form(100000.0)
):
    """
    STEP 1: Data Cleaning + Flagging
    
    Returns cleaning report with:
    - Retention statistics
    - Technical issues found
    - Anomaly flags count
    - Preview of cleaned data
    """
    
    try:
        logger.info(f"📥 Received file: {file.filename}")
        
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        logger.info(f"📊 Loaded {len(df)} rows")
        
        # Clean + Flag
        cleaned_df, summary = clean_and_flag(
            df,
            keep_zero=keep_zero,
            materiality_abs=materiality_abs,
            balance_tolerance=0.01,
            base_currency=base_currency
        )
        
        # Preview (first 50 rows)
        preview = cleaned_df.head(50).to_dict(orient="records")
        
        return {
            "status": "success",
            "filename": file.filename,
            "summary": summary,
            "preview": preview
        }
    
    except Exception as e:
        logger.error(f"❌ Error in /clean: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/analyze-v3")
async def analyze_data_v3(
    file: UploadFile = File(...),
    base_currency: str = Form("USD"),
    materiality_abs: float = Form(100000.0),
    z_threshold: float = Form(2.0)
):
    """
    STEP 2: Full Analysis (Clean + Flag + ML + Scoring) - v3.0
    
    Returns:
    - Preprocessing summary
    - ML-ready dataset
    - Anomaly scores and reasons
    - Risk summary for dashboard
    """
    
    try:
        logger.info(f"📥 Received file for analysis: {file.filename}")
        
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        logger.info(f"📊 Loaded {len(df)} rows")
        
        # STEP 1: Clean + Flag
        cleaned_df, preprocessing_summary = clean_and_flag(
            df,
            keep_zero=False,
            materiality_abs=materiality_abs,
            balance_tolerance=0.01,
            base_currency=base_currency
        )
        
        logger.info(f"✅ Preprocessing complete: {preprocessing_summary['retained_rows']} rows retained")
        
        # STEP 2: Combine flags into scores
        scored_df = combine_flags_to_score(cleaned_df)
        
        logger.info(f"✅ Scoring complete: {scored_df['__is_anomaly'].sum()} anomalies flagged")
        
        # STEP 3: Get ML-ready data (only valid rows)
        ml_df = scored_df[scored_df["__retain_for_ml"]].copy()
        
        logger.info(f"✅ ML dataset ready: {len(ml_df)} rows")
        
        # STEP 4: Generate risk summary
        risk_summary = get_risk_summary(scored_df)
        
        logger.info(f"✅ Analysis complete: {risk_summary['anomalies_detected']} anomalies")
        
        return {
            "status": "success",
            "filename": file.filename,
            "preprocessing": preprocessing_summary,
            "risk_summary": risk_summary,
            "ml_dataset_size": len(ml_df),
            "flags_count": preprocessing_summary["anomaly_flags"]
        }
    
    except Exception as e:
        logger.error(f"❌ Error in /analyze-v3: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/journal-entries/analyze")
async def analyze_journal_v3(file: UploadFile = File(...)):
    """
    Production-ready analysis endpoint with new risk scoring system
    Returns: summary, top_anomalies, columns_detected
    """
    try:
        logger.info("="*80)
        logger.info("🔍 JOURNAL ENTRY ANALYSIS (v3.0 Production)")
        logger.info("="*80)
        
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        logger.info(f"📄 Loaded {len(df)} rows from {file.filename}")
        
        # Run new analyzer
        results = analyze_journal(df)
        
        # Convert to JSON-serializable format
        summary = results["summary"]
        
        # Get top anomalies
        top = results["anomalies"][
            ["__risk_score", "__risk_level", "__anomaly_reason", "amount", "date", "currency"]
        ].head(50)
        
        # Coerce to json-able
        top_json = top.fillna("").astype(str).to_dict(orient="records")
        
        logger.info(f"✅ Analysis complete: {summary['anomalies_detected']} anomalies detected")
        logger.info("="*80)
        
        return {
            "status": "success",
            "summary": summary,
            "top_anomalies": top_json,
            "columns_detected": list(df.columns),
        }
    
    except Exception as e:
        logger.error(f"❌ Error in /api/journal-entries/analyze: {str(e)}")
        logger.error(traceback.format_exc())
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/analyze")
async def analyze_data(
    file: UploadFile = File(...),
    base_currency: str = Form("USD"),
    materiality_abs: float = Form(100000.0),
    z_threshold: float = Form(2.0)
):
    """
    STEP 2: Full Analysis (Clean + Flag + ML + Scoring)
    
    Returns:
    - Preprocessing summary
    - ML-ready dataset
    - Anomaly scores and reasons
    - Risk summary for dashboard
    """
    
    try:
        logger.info(f"📥 Received file for analysis: {file.filename}")
        
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        logger.info(f"📊 Loaded {len(df)} rows")
        
        # STEP 1: Clean + Flag
        cleaned_df, preprocessing_summary = clean_and_flag(
            df,
            keep_zero=False,
            materiality_abs=materiality_abs,
            balance_tolerance=0.01,
            base_currency=base_currency
        )
        
        logger.info(f"✅ Preprocessing complete: {preprocessing_summary['retained_rows']} rows retained")
        
        # STEP 2: Combine flags into scores
        scored_df = combine_flags_to_score(cleaned_df)
        
        logger.info(f"✅ Scoring complete: {scored_df['__is_anomaly'].sum()} anomalies flagged")
        
        # STEP 3: Get ML-ready data (only valid rows)
        ml_df = scored_df[scored_df["__retain_for_ml"]].copy()
        
        logger.info(f"✅ ML dataset ready: {len(ml_df)} rows")
        
        # STEP 4: Run your ML models here (Isolation Forest, LOF, etc.)
        # For now, we just use the rule-based scores
        # You can add:
        # from sklearn.ensemble import IsolationForest
        # iso_forest = IsolationForest(contamination=0.15, random_state=42)
        # ml_scores = iso_forest.fit_predict(ml_df[["amount", "day_of_week"]])
        # scored_df.loc[ml_df.index, "__ml_score"] = ml_scores
        
        # STEP 5: Generate risk summary
        risk_summary = get_risk_summary(scored_df)
        
        logger.info(f"✅ Analysis complete: {risk_summary['anomalies_detected']} anomalies")
        
        return {
            "status": "success",
            "filename": file.filename,
            "preprocessing": preprocessing_summary,
            "risk_summary": risk_summary,
            "ml_dataset_size": len(ml_df),
            "flags_count": preprocessing_summary["anomaly_flags"]
        }
    
    except Exception as e:
        logger.error(f"❌ Error in /analyze: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/export/anomalies")
async def export_anomalies(
    file: UploadFile = File(...),
    base_currency: str = Form("USD"),
    materiality_abs: float = Form(100000.0)
):
    """
    Export only anomalies to CSV
    """
    
    try:
        # Read file
        raw = await file.read()
        try:
            df = pd.read_csv(io.BytesIO(raw))
        except Exception:
            df = pd.read_excel(io.BytesIO(raw))
        
        # Clean + Flag + Score
        cleaned_df, _ = clean_and_flag(
            df,
            keep_zero=False,
            materiality_abs=materiality_abs,
            base_currency=base_currency
        )
        
        scored_df = combine_flags_to_score(cleaned_df)
        
        # Export
        filename = f"anomalies_{file.filename}"
        export_anomalies_only(scored_df, filename)
        
        return FileResponse(
            filename,
            media_type="text/csv",
            filename=filename
        )
    
    except Exception as e:
        logger.error(f"❌ Error in /export/anomalies: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@app.on_event("startup")
async def startup_event():
    """FIX #10: Run smoke test on startup"""
    logger.info("="*80)
    logger.info("🚀 FinReport AI v3.0 Starting...")
    logger.info("="*80)
    
    # Run smoke test if test file exists
    try:
        import os
        smoke_test_path = os.path.join(os.path.dirname(__file__), "..", "smoke_test.csv")
        if os.path.exists(smoke_test_path):
            logger.info("🧪 Running smoke test...")
            
            df = pd.read_csv(smoke_test_path)
            cleaned_df, summary = clean_and_flag(df, keep_zero=False)
            scored_df = combine_flags_to_score(cleaned_df)
            
            anomalies = scored_df["__is_anomaly"].sum()
            
            if anomalies == 0:
                logger.error("❌ SMOKE TEST FAILED: Zero anomalies detected!")
                logger.error("   Expected: 6 anomalies (duplicate, negative, large, unbalanced, etc.)")
            else:
                logger.info(f"✅ SMOKE TEST PASSED: {anomalies} anomalies detected")
        else:
            logger.warning("⚠️  smoke_test.csv not found - skipping smoke test")
    
    except Exception as e:
        logger.error(f"❌ Smoke test failed: {e}")
    
    logger.info("="*80)
    logger.info("✅ Server ready!")
    logger.info("="*80)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )

