@echo off
REM ============================================================
REM Deep Research Engine — Standalone Launcher (Windows)
REM Double-click this file to start the application.
REM ============================================================

cd /d "%~dp0"

where python >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo ERROR: Python 3 is required but not found.
    echo Install it from https://www.python.org/downloads/
    pause
    exit /b 1
)

python -c "import litellm" >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo Installing dependencies (first run only)...
    python -m pip install -e . --quiet
)

echo Starting Deep Research Engine...
python run_research.py
