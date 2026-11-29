@echo off
title Motor Monitoring System Launcher
echo Starting Motor Monitoring System...
echo ==========================================

if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo Failed to create virtual environment. Is Python installed and in PATH?
        pause
        exit /b 1
    )
)

call .venv\Scripts\activate.bat

echo Installing/updating dependencies...
pip install -r requirements.txt
if errorlevel 1 (
    echo Failed to install dependencies.
    pause
    exit /b 1
)

echo.
echo Starting services...
echo ==========================================

REM Start data collector in background
start "Motor Data Collector" cmd /c "call .venv\Scripts\activate.bat && python data_collector.py"

REM Give collector time to connect
timeout /t 3 /nobreak >nul

REM Start dashboard (this will keep running in new window)
start "Motor Dashboard" cmd /c "call .venv\Scripts\activate.bat && streamlit run realtime_dashboard.py"

echo.
echo ==========================================
echo Services launched successfully!
echo ==========================================
echo.
echo Dashboard: http://localhost:8501
echo Data collector: logging to data/motor_data_YYYYMMDD.csv
echo.
echo Two console windows are now running:
echo   1. "Motor Data Collector" - background CSV logging
echo   2. "Motor Dashboard" - Streamlit web interface
echo.
echo Close those windows to stop the services.
echo This launcher window can be closed.
echo ==========================================

REM Keep this window open for a moment so user can read
timeout /t 5 /nobreak >nul