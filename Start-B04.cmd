@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv
    if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -m pip install -r backend\requirements-test.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" scripts\local.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Startup failed. See the message above and docs\B04.md.
pause
exit /b 1
