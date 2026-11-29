@echo off
title Fix Mosquitto for Motor Monitoring
echo ==========================================
echo Configuring Mosquitto for LAN access...
echo ==========================================

REM Check if running as admin
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo.
    echo ERROR: This script requires Administrator privileges.
    echo Right-click and select "Run as Administrator".
    echo.
    pause
    exit /b 1
)

set MOSQUITTO_DIR=C:\Program Files\mosquitto
set CONFIG_FILE=%MOSQUITTO_DIR%\mosquitto.conf
set LOCAL_CONFIG=C:\Users\fredr\Downloads\Motor_Monitoring_System\mosquitto.conf

echo.
echo 1. Backing up original config...
if exist "%CONFIG_FILE%" (
    copy "%CONFIG_FILE%" "%CONFIG_FILE%.bak" >nul
    echo    Backed up to %CONFIG_FILE%.bak
) else (
    echo    No existing config found.
)

echo.
echo 2. Writing new config...
(
    echo # Motor Monitoring System - MQTT Broker Config
    echo # Listens on all interfaces for ESP32 connectivity
    echo listener 1883 0.0.0.0
    echo allow_anonymous true
    echo persistence true
    echo persistence_location %MOSQUITTO_DIR%\data
    echo log_dest file %MOSQUITTO_DIR%\mosquitto.log
    echo log_type all
) > "%CONFIG_FILE%"

echo    Written to %CONFIG_FILE%

echo.
echo 3. Creating data directory...
if not exist "%MOSQUITTO_DIR%\data" mkdir "%MOSQUITTO_DIR%\data"

echo.
echo 4. Adding Windows Firewall rule for port 1883...
netsh advfirewall firewall show rule name="MQTT Mosquitto" >nul 2>&1
if %errorLevel% neq 0 (
    netsh advfirewall firewall add rule name="MQTT Mosquitto" dir=in action=allow protocol=TCP localport=1883
    echo    Firewall rule added.
) else (
    echo    Firewall rule already exists.
)

echo.
echo 5. Restarting Mosquitto service...
net stop mosquitto >nul 2>&1
timeout /t 2 /nobreak >nul
net start mosquitto >nul 2>&1

timeout /t 2 /nobreak >nul

echo.
echo 6. Verifying Mosquitto is listening on all interfaces...
netstat -an | findstr 1883

echo.
echo ==========================================
echo Mosquitto configured for LAN access!
echo ==========================================
echo.
echo ESP32 should now connect to: 10.67.253.201:1883
echo.
echo To test: mosquitto_sub -h 172.30.241.42 -t motor/telemetry -v
echo.
pause