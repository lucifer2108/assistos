@echo off
REM ASSIST OS - start the OpenAI-compatible server for Open WebUI
setlocal
call .venv\Scripts\activate.bat

REM Load config\.env into this shell if present (skips blank lines and comments)
if exist config\.env (
    for /f "usebackq tokens=1,* delims==" %%A in (`findstr /r "^[A-Za-z]" config\.env`) do (
        set "%%A=%%B"
    )
)

echo Starting ASSIST OS on http://localhost:%ASSISTAI_PORT% ...
python -m assistai.cli.main serve
endlocal
