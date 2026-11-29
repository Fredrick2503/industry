import json
import csv
import threading
import time
from datetime import datetime
from pathlib import Path
import paho.mqtt.client as mqtt


BROKER_HOST = "10.67.253.201"
BROKER_PORT = 1883
TOPIC_TELEMETRY = "motor/telemetry"
TOPIC_STATUS = "motor/status"
CSV_DIR = Path("data")
CSV_DIR.mkdir(exist_ok=True)

CSV_FILE = CSV_DIR / f"motor_data_{datetime.now().strftime('%Y%m%d')}.csv"
CSV_HEADERS = [
    "timestamp", "time_ms", "mode", "pwm", "direction",
    "x_mean", "y_mean", "z_mean",
    "x_rms", "y_rms", "z_rms", "total_rms",
    "x_p2p", "y_p2p", "z_p2p", "rpm",
    "motor_running", "status_pwm", "status_mode", "status_direction"
]

client = mqtt.Client(client_id="motor_data_collector")
connected = False
latest_status = {}
csv_lock = threading.Lock()


def on_connect(client, userdata, flags, rc):
    global connected
    if rc == 0:
        connected = True
        print(f"[{datetime.now()}] Connected to MQTT broker")
        client.subscribe([(TOPIC_TELEMETRY, 0), (TOPIC_STATUS, 0)])
    else:
        connected = False
        print(f"[{datetime.now()}] Connection failed with code {rc}")


def on_disconnect(client, userdata, rc):
    global connected
    connected = False
    print(f"[{datetime.now()}] Disconnected from MQTT broker")


def on_message(client, userdata, msg):
    global latest_status
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        if msg.topic == TOPIC_TELEMETRY:
            write_telemetry(payload)
        elif msg.topic == TOPIC_STATUS:
            latest_status = payload
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        print(f"[{datetime.now()}] Error parsing message: {e}")


def write_telemetry(telemetry):
    timestamp = datetime.now().isoformat()
    row = [
        timestamp,
        telemetry.get("time_ms", 0),
        telemetry.get("mode", "MANUAL"),
        telemetry.get("pwm", 0),
        telemetry.get("direction", "FWD"),
        telemetry.get("x_mean", 0),
        telemetry.get("y_mean", 0),
        telemetry.get("z_mean", 0),
        telemetry.get("x_rms", 0),
        telemetry.get("y_rms", 0),
        telemetry.get("z_rms", 0),
        telemetry.get("total_rms", 0),
        telemetry.get("x_p2p", 0),
        telemetry.get("y_p2p", 0),
        telemetry.get("z_p2p", 0),
        telemetry.get("rpm", 0),
        latest_status.get("motor_running", False),
        latest_status.get("pwm", 0),
        latest_status.get("mode", "MANUAL"),
        latest_status.get("direction", "FWD"),
    ]

    with csv_lock:
        file_exists = CSV_FILE.exists()
        with open(CSV_FILE, "a", newline="") as f:
            writer = csv.writer(f)
            if not file_exists:
                writer.writerow(CSV_HEADERS)
            writer.writerow(row)


def rotate_csv():
    global CSV_FILE
    new_file = CSV_DIR / f"motor_data_{datetime.now().strftime('%Y%m%d')}.csv"
    if new_file != CSV_FILE:
        CSV_FILE = new_file
        print(f"[{datetime.now()}] Rotated to new CSV file: {CSV_FILE}")


def run_collector():
    global connected
    client.on_connect = on_connect
    client.on_disconnect = on_disconnect
    client.on_message = on_message

    print(f"[{datetime.now()}] Starting data collector...")
    print(f"[{datetime.now()}] CSV output: {CSV_FILE}")

    while True:
        try:
            if not connected:
                client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
                client.loop_start()
            else:
                rotate_csv()
            time.sleep(5)
        except KeyboardInterrupt:
            print(f"\n[{datetime.now()}] Shutting down...")
            break
        except Exception as e:
            print(f"[{datetime.now()}] Error: {e}")
            time.sleep(5)

    client.loop_stop()
    client.disconnect()


if __name__ == "__main__":
    run_collector()