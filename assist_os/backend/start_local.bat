@echo off
setlocal
cd /d "%~dp0"

py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 is required. Install it with: winget install --id Python.Python.3.12
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 exit /b 1
)

call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist ".env" (
  copy ".env.example" ".env" >nul
  python -c "from pathlib import Path; import secrets; p=Path('.env'); s=p.read_text(); s=s.replace('AUTH_JWT_SECRET=change-me-to-64-char-random-secret','AUTH_JWT_SECRET='+secrets.token_hex(32)); s=s.replace('VAULT_MASTER_KEY=change-me-to-64-char-vault-master-key','VAULT_MASTER_KEY='+secrets.token_hex(32)); p.write_text(s)"
)

echo.
echo Starting ASSIST OS API at http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
echo Workstation: http://127.0.0.1:3000

start "ASSIST OS Frontend" python -m http.server 3000 --directory "..\frontend\dist"
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
