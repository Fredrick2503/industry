@echo off
echo Starting Motor Monitoring System...
echo ==========================================

if not exist ".venv" (
    echo Creating virtual environment...
    python -m venv .venv
)

call .venv\Scripts\activate.bat

echo Installing dependencies...
pip install -r requirements.txt

echo.
echo Starting data collector in background...
start "Data Collector" cmd /k "python data_collector.py"

timeout /t 3 /nobreak >nul

echo Starting Historical Analytics Dashboard...
start "Historical Analytics Dashboard" cmd /k "streamlit run analytics_dashboard.py"

echo.
echo ==========================================
echo Services started!
echo Dashboard: http://localhost:8501
echo Data collector logging to data/motor_data_YYYYMMDD.csv
echo Close the console windows to stop services.
echo ==========================================