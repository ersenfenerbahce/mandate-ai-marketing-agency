@echo off
setlocal
cd /d "%~dp0"
if "%PORT%"=="" set PORT=8787
if not exist ".venv" (
  python -m venv .venv
)
.\.venv\Scripts\pip install -q -r requirements.txt
echo Starting MANDATE Independent AI Marketing Agency on http://127.0.0.1:%PORT%
.\.venv\Scripts\uvicorn backend.main:app --host 127.0.0.1 --port %PORT%
