@echo off
setlocal
cd /d "%~dp0"
title ESP32 Motor MQTT Dashboard Setup

echo ================================================
echo   ESP32 MOTOR MQTT - PYTHON DASHBOARD SETUP
echo ================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
  echo ERROR: Python was not found.
  echo Install Python 3.10 or newer from https://www.python.org/downloads/
  echo During installation, enable "Add Python to PATH".
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/4] Creating Python virtual environment...
  python -m venv .venv
  if errorlevel 1 goto :error
) else (
  echo [1/4] Python virtual environment already exists.
)

echo.
echo [2/4] Installing Python packages...
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
if errorlevel 1 goto :error
pip install -r requirements_mqtt_dashboard.txt
if errorlevel 1 goto :error

if not exist "mosquitto.conf" (
  echo listener 1883 0.0.0.0>mosquitto.conf
  echo allow_anonymous true>>mosquitto.conf
)

echo.
echo [3/4] Looking for Mosquitto MQTT broker...
set "MOSQ_EXE="
for /f "delims=" %%I in ('where mosquitto 2^>nul') do if not defined MOSQ_EXE set "MOSQ_EXE=%%I"
if not defined MOSQ_EXE if exist "%ProgramFiles%\mosquitto\mosquitto.exe" set "MOSQ_EXE=%ProgramFiles%\mosquitto\mosquitto.exe"
if not defined MOSQ_EXE if exist "%ProgramFiles(x86)%\mosquitto\mosquitto.exe" set "MOSQ_EXE=%ProgramFiles(x86)%\mosquitto\mosquitto.exe"

if defined MOSQ_EXE (
  echo Found: %MOSQ_EXE%
  echo Starting Mosquitto in a separate window...
  start "Mosquitto MQTT Broker" "%MOSQ_EXE%" -c "%CD%\mosquitto.conf" -v
  timeout /t 2 /nobreak >nul
) else (
  echo Mosquitto was not found on this PC.
  echo Install it from https://mosquitto.org/download/
  echo Then run setup.bat again.
  start "" "https://mosquitto.org/download/"
  pause
  exit /b 1
)

echo.
echo [4/4] Starting Streamlit dashboard...
echo Dashboard URL: http://localhost:8501
echo Keep this window open while using the dashboard.
echo.
streamlit run motor_dashboard.py

goto :eof

:error
echo.
echo SETUP FAILED. Read the error above, fix it, and run setup.bat again.
pause
exit /b 1
