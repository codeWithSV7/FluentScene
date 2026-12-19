@echo off
setlocal
cd /d "%~dp0"
title FluentScene - English practice
if not exist ".venv\Scripts\python.exe" (
    echo Creating the local Python environment...
    where py >nul 2>nul
    if errorlevel 1 (
        python -m venv .venv
    ) else (
        py -3 -m venv .venv
    )
)
if not exist ".venv\Scripts\python.exe" goto problem
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto problem
".venv\Scripts\python.exe" start.py || goto problem
exit /b 0
:problem
echo Could not start FluentScene. Check that Python 3.11 or 3.12 is installed and review the error above.
pause
exit /b 1
