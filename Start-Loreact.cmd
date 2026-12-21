@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
    python preview.py
) else (
    py -3 preview.py
)
if errorlevel 1 pause
