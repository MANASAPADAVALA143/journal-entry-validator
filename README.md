# Journal Entry Validator - FinReport AI v3.0

Production-ready journal entry validation system with advanced anomaly detection.

## 🚀 Features

- **Production-Grade Data Preprocessing** - All 10 critical fixes implemented
- **Currency-Aware Scoring** - Multi-currency support with configurable thresholds
- **ML Ensemble Detection** - Isolation Forest, LOF, and One-Class SVM
- **Rule-Based Anomaly Detection** - 11+ anomaly flags with weighted scoring
- **FastAPI Backend** - RESTful API with comprehensive endpoints
- **React Frontend** - Modern UI with real-time analysis

## 📁 Project Structure

```
Journal Entry Validator/
├── backend/
│   ├── app/
│   │   ├── core/
│   │   │   ├── config.py          # Currency thresholds & scoring weights
│   │   │   ├── data_preprocessor.py # Production preprocessing (10 fixes)
│   │   │   ├── rules_combiner.py   # Flag-to-score conversion
│   │   │   ├── risk_scorer.py      # Rule-based scoring
│   │   │   └── ml_detector.py      # ML ensemble models
│   │   ├── services/
│   │   │   └── analyzer.py         # Main analysis orchestrator
│   │   └── main.py                 # FastAPI application
│   ├── requirements.txt
│   ├── start_server.py
│   └── smoke_test.csv
│
└── frontend/
    ├── src/
    │   ├── components/
    │   │   └── JournalEntryValidator.tsx
    │   └── App.tsx
    ├── package.json
    └── vite.config.ts
```

## 🛠️ Setup

### Backend

```bash
cd backend
pip install -r requirements.txt
python start_server.py
```

Server runs on `http://localhost:8000`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs on `http://localhost:5173`

## 📡 API Endpoints

- `GET /health` - Health check
- `POST /clean` - Data cleaning + flagging
- `POST /analyze` - Full analysis (clean + flag + score)
- `POST /api/journal-entries/analyze` - Production analysis endpoint
- `POST /export/anomalies` - Export anomalies to CSV

## 🔧 Configuration

Edit `backend/app/core/config.py` to customize:
- Base currency
- Materiality thresholds per currency
- Scoring weights
- ML contamination rate

## 📊 Anomaly Detection

The system detects:
- Duplicates (document + composite)
- Unbalanced entries
- Negative debits/credits
- Manual entries
- Reversals
- After-hours postings
- Round amounts
- Large amounts (materiality)
- Foreign currency
- Risky keywords
- Weekend/month-end patterns

## 🧪 Testing

Run smoke test:
```bash
cd backend
python -m pytest
```

Or use the built-in smoke test on server startup.

## 📝 License

Proprietary - All rights reserved

## 👥 Contributors

FinReport AI Team
