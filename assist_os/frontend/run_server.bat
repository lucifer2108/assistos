@echo off
setlocal
cd /d "%~dp0"

where node >nul 2>nul
if errorlevel 1 (
  echo Node.js 22 or newer is required to build the workstation.
  exit /b 1
)

for /f "tokens=1 delims=v." %%V in ('node --version') do set "NODE_MAJOR=%%V"
if %NODE_MAJOR% LSS 22 (
  echo Node.js 22 or newer is required. Current version:
  node --version
  exit /b 1
)

if not exist "node_modules\.bin\vite.cmd" (
  call npm.cmd ci
  if errorlevel 1 exit /b 1
)
call npm.cmd run build
if errorlevel 1 exit /b 1

echo.
echo Workstation: http://127.0.0.1:3000
echo Press Ctrl+C to stop.
python -m http.server 3000 --directory dist
