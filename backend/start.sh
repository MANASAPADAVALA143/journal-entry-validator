#!/bin/bash
echo "Starting FinReport AI Backend..."
echo ""
python3 -m uvicorn app.main:app --reload --port 8000




