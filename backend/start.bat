@echo off
echo Starting FinReport AI Backend...
echo.
python -m uvicorn app.main:app --reload --port 8000




