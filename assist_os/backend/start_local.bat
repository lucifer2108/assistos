@echo off
setlocal
cd /d "%~dp0"

set "FRONTEND_DIR=%~dp0..\frontend"

py -3.12 --version >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 is required. Install it with: winget install --id Python.Python.3.12
  exit /b 1
)

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js 22 or newer is required to build the workstation.
  echo Install it with: winget install --id OpenJS.NodeJS.LTS
  exit /b 1
)

for /f "tokens=1 delims=v." %%V in ('node --version') do set "NODE_MAJOR=%%V"
if %NODE_MAJOR% LSS 22 (
  echo Node.js 22 or newer is required. Current version:
  node --version
  exit /b 1
)

pushd "%FRONTEND_DIR%"
if not exist "node_modules\.bin\vite.cmd" (
  call npm.cmd ci
  if errorlevel 1 exit /b 1
)
call npm.cmd run build
if errorlevel 1 exit /b 1
popd

if not exist ".venv312\Scripts\python.exe" (
  py -3.12 -m venv .venv312
  if errorlevel 1 exit /b 1
)

call ".venv312\Scripts\activate.bat"
python -m pip install -r requirements.txt
if errorlevel 1 exit /b 1

if not exist ".env" (
  copy ".env.example" ".env" >nul
  python -c "from pathlib import Path; import secrets; p=Path('.env'); s=p.read_text(); s=s.replace('AUTH_JWT_SECRET=change-me-to-64-char-random-secret','AUTH_JWT_SECRET='+secrets.token_hex(32)); s=s.replace('VAULT_MASTER_KEY=change-me-to-64-char-vault-master-key','VAULT_MASTER_KEY='+secrets.token_hex(32)); p.write_text(s)"
)

echo.
echo Starting ASSIST OS API at http://127.0.0.1:8000
echo API docs: http://127.0.0.1:8000/docs
echo Workstation: http://127.0.0.1:3000

start "ASSIST OS Workstation" /D "%FRONTEND_DIR%" "%ComSpec%" /c "py -3.12 -m http.server 3000 --bind 127.0.0.1 --directory dist"
powershell -NoProfile -Command "try { if ((Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2).StatusCode -eq 200) { exit 0 } } catch {}; exit 1"
if not errorlevel 1 (
  echo An ASSIST OS API is already healthy on port 8000; reusing it.
  exit /b 0
)
python -m uvicorn src.main:app --reload --host 127.0.0.1 --port 8000
