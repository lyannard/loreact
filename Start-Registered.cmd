@echo off
setlocal
cd /d "%~dp0backend"
if not exist ".venv\Scripts\python.exe" goto setup
if not exist ".env" goto setup
echo Starting the registered workspace. Open the exact PUBLIC_BASE_URL from backend\.env.
".venv\Scripts\python.exe" -m uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --no-access-log
if errorlevel 1 pause
exit /b
:setup
echo Configure the identity service and run migrations first. Read docs\PHASE6.md.
pause
exit /b 1
