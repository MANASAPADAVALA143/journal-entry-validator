@echo off
echo ========================================
echo Starting FinReport AI Frontend Server
echo ========================================
echo.
cd /d "%~dp0frontend"
echo Current directory: %CD%
echo.
echo Starting frontend on http://localhost:5173
echo Press Ctrl+C to stop
echo.
npm run dev
pause




