ESP32 MOTOR MONITORING SYSTEM
=============================

FILES
-----
esp32_motor_mqtt/esp32_motor_mqtt.ino   ESP32 firmware (Arduino)
motor_dashboard.py                       Original Streamlit dashboard
realtime_dashboard.py                    Enhanced real-time dashboard with graphs
data_collector.py                        Background CSV data collector
csv_viewer.py                            Offline CSV data analyzer & plotter
run_services.py                          Python launcher for both services
run.bat / run.ps1                        Windows launchers
requirements.txt                         Python dependencies
mosquitto.conf                           Local MQTT broker configuration
README.txt                               This file

WINDOWS SETUP (Quick Start)
---------------------------
1. Install Python 3.10+ from https://www.python.org/downloads/
   Enable "Add Python to PATH" during installation.
2. Install Mosquitto from https://mosquitto.org/download/
3. Extract this folder somewhere convenient.
4. Run: .\run.ps1  (or double-click run.bat)
   - Creates virtual environment
   - Installs dependencies
   - Starts data collector (logs to data/motor_data_YYYYMMDD.csv)
   - Starts real-time dashboard at http://localhost:8501

ALTERNATIVE: Manual Start
-------------------------
.venv\Scripts\activate
pip install -r requirements.txt

# Terminal 1: Data collector (background)
python data_collector.py

# Terminal 2: Real-time dashboard
streamlit run realtime_dashboard.py

ESP32 CONFIGURATION
-------------------
1. Open esp32_motor_mqtt/esp32_motor_mqtt.ino in Arduino IDE.
2. Install PubSubClient library by Nick O'Leary.
3. Set WIFI_SSID and WIFI_PASSWORD to your 2.4 GHz Wi-Fi credentials.
4. Find your PC's Wi-Fi IPv4 address with `ipconfig`.
5. Set MQTT_BROKER in the sketch to that PC IPv4 address.
   Do NOT use 127.0.0.1 or localhost in the ESP32 sketch.
6. Select your ESP32 board and upload the sketch.
7. Keep the PC and ESP32 on the same local network.

MQTT TOPICS
-----------
motor/telemetry  ESP32 publishes sensor readings as JSON
motor/status     ESP32 publishes motor state as JSON
motor/command    Python publishes commands as text

COMMANDS
--------
START
STOP
SPEED 150
DIR FWD
DIR REV
SWEEP 80 255 15 5
RAMP 80 220 10
ABORT

DATA STORAGE
------------
CSV files saved to data/motor_data_YYYYMMDD.csv with columns:
timestamp, time_ms, mode, pwm, direction,
x_mean, y_mean, z_mean,
x_rms, y_rms, z_rms, total_rms,
x_p2p, y_p2p, z_p2p, rpm,
motor_running, status_pwm, status_mode, status_direction

New file created daily at midnight.

OFFLINE ANALYSIS
----------------
python csv_viewer.py              # Lists available files, select to plot
python csv_viewer.py data/motor_data_20240115.csv  # Direct file

Generates matplotlib plots: RPM/PWM, vibration RMS, peak-to-peak, distributions, statistics.

SECURITY NOTE
-------------
This configuration allows anonymous MQTT access on the local network.
Use only on a trusted private network. Do not expose TCP port 1883 to the
public internet. For production deployment, configure authentication,
ACLs, and TLS.