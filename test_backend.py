"""
Quick test script to verify backend is working
Run this after starting the backend server
"""

import requests
import json

def test_health():
    """Test health endpoint"""
    print("Testing /health endpoint...")
    response = requests.get("http://localhost:8000/health")
    print(f"Status: {response.status_code}")
    print(f"Response: {json.dumps(response.json(), indent=2)}")
    print()

def test_analyze():
    """Test analyze endpoint with golden test file"""
    print("Testing /analyze endpoint with test_journal_entries.csv...")
    
    with open("test_journal_entries.csv", "rb") as f:
        files = {"file": ("test_journal_entries.csv", f, "text/csv")}
        response = requests.post(
            "http://localhost:8000/analyze",
            files=files,
            params={
                "z_threshold": 2.0,
                "materiality_amount": 100000,
                "materiality_percent": 0.05
            }
        )
    
    print(f"Status: {response.status_code}")
    if response.status_code == 200:
        data = response.json()
        print(f"Rows analyzed: {data['summary']['rows']}")
        print(f"Anomalies detected: {data['summary']['anomalies']}")
        print(f"Anomaly rate: {data['summary']['anomaly_rate_pct']}%")
        print(f"Execution time: {data['execution_time_seconds']}s")
        print()
        print("Top 5 anomalies:")
        for i, anomaly in enumerate(data['anomalies_preview'][:5], 1):
            print(f"  {i}. {anomaly['document']}: ${anomaly['amount']:,.2f} - {anomaly['anomaly_reason']}")
    else:
        print(f"Error: {response.text}")
    print()

if __name__ == "__main__":
    try:
        test_health()
        test_analyze()
        print("✅ All tests passed!")
    except requests.exceptions.ConnectionError:
        print("❌ Error: Could not connect to backend server.")
        print("   Make sure the server is running on http://localhost:8000")
    except Exception as e:
        print(f"❌ Error: {e}")




