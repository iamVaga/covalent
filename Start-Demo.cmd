@echo off
cd /d "%~dp0"
set MODE=demo
set ACCOUNTS={}
set DATA_DIR=%~dp0data
python -c "import uvicorn,fastapi,httpx" 2>nul
if errorlevel 1 (
 echo Python 3.13 and project dependencies are required. See README.md.
 pause
 exit /b 1
)
echo Open http://127.0.0.1:8766 in a browser. Press Ctrl+C to stop.
python -m uvicorn app:app --host 127.0.0.1 --port 8766
if errorlevel 1 pause
