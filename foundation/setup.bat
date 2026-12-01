@echo off
REM ASSIST OS - one-time setup (Windows cmd)
setlocal

echo === ASSIST OS setup ===

where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found on PATH. Install Python 3.10+ from https://python.org and re-run this script.
    exit /b 1
)

python -m venv .venv
call .venv\Scripts\activate.bat

python -m pip install --upgrade pip
pip install -e .

if not exist config\.env (
    copy config\.env.example config\.env
    echo Created config\.env from the example. Edit it if you need to change the port, model, or API key.
)

echo.
echo Setup complete.
echo Next: run "start.bat" to launch the server, and make sure Ollama is running
echo   (install from https://ollama.com, then: ollama pull qwen2.5:7b)
endlocal
