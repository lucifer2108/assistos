@echo off
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11+ is required. Install it and enable "Add Python to PATH".
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  python -m venv .venv
  if errorlevel 1 exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo Created backend\.env. Edit DATABASE_URL and set a private AUTH_JWT_SECRET before using accounts.
)

echo.
echo Starting ASSIST OS API at http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
