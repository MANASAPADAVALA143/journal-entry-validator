#!/usr/bin/env python
"""
Startup script for FinReport AI Backend Server
"""
import uvicorn
import sys
import os

# Change to backend directory
os.chdir(os.path.dirname(os.path.abspath(__file__)))

if __name__ == "__main__":
    print("="*80)
    print("🚀 Starting FinReport AI v3.0 Backend Server...")
    print("="*80)
    print()
    print("Server will be available at: http://localhost:8000")
    print("Press Ctrl+C to stop the server")
    print()
    print("="*80)
    print()
    
    try:
        uvicorn.run(
            "app.main:app",
            host="0.0.0.0",
            port=8000,
            reload=True,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\n\n🛑 Server stopped by user")
        sys.exit(0)
    except Exception as e:
        print(f"\n\n❌ Error starting server: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


