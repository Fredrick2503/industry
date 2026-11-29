import json
import queue
import threading
from collections import deque

import paho.mqtt.client as mqtt
import streamlit as st

# Python dashboard connects to the broker on THIS computer.
# If Mosquitto runs on another machine, change BROKER_HOST.
BROKER_HOST = "10.67.253.201"
BROKER_PORT = 1883
TOPIC_TELEMETRY = "motor/telemetry"
TOPIC_COMMAND = "motor/command"
TOPIC_STATUS = "motor/status"

messages = queue.Queue()


def on_connect(client, userdata, flags, rc):
    if rc == 0:
        client.subscribe([(TOPIC_TELEMETRY, 0), (TOPIC_STATUS, 0)])


def on_message(client, userdata, msg):
    try:
        payload = json.loads(msg.payload.decode("utf-8"))
        messages.put((msg.topic, payload))
    except (UnicodeDecodeError, json.JSONDecodeError):
        pass


@st.cache_resource
def mqtt_client_resource():
    client = mqtt.Client(client_id="python_motor_dashboard")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()
    return client


st.set_page_config(page_title="Motor Monitoring Dashboard", page_icon="⚙️", layout="wide")
st.title("ESP32 Motor Monitoring Dashboard")
st.caption("Live MQTT telemetry · GY-61 vibration · IR RPM · L298N motor control")

client = mqtt_client_resource()

if "history" not in st.session_state:
    st.session_state.history = {
        "time": deque(maxlen=120),
        "rpm": deque(maxlen=120),
        "pwm": deque(maxlen=120),
        "x_rms": deque(maxlen=120),
        "y_rms": deque(maxlen=120),
        "z_rms": deque(maxlen=120),
        "total_rms": deque(maxlen=120),
    }
if "latest" not in st.session_state:
    st.session_state.latest = {}
if "status" not in st.session_state:
    st.session_state.status = {}


def send_command(command: str):
    if client.is_connected():
        client.publish(TOPIC_COMMAND, command)
        st.toast(f"Sent: {command}")
    else:
        st.error("MQTT is disconnected. Check Mosquitto and broker settings.")


with st.sidebar:
    st.header("Motor controls")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("START", type="primary", use_container_width=True):
            send_command("START")
    with col_b:
        if st.button("STOP", type="secondary", use_container_width=True):
            send_command("STOP")

    speed = st.slider("Motor PWM", min_value=0, max_value=255, value=150)
    if st.button("Set speed", use_container_width=True):
        send_command(f"SPEED {speed}")

    st.divider()
    st.subheader("Direction")
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Forward", use_container_width=True):
            send_command("DIR FWD")
    with col_b:
        if st.button("Reverse", use_container_width=True):
            send_command("DIR REV")

    st.divider()
    st.subheader("Automatic tests")
    sweep_start = st.number_input("Sweep start PWM", 0, 255, 80)
    sweep_end = st.number_input("Sweep end PWM", 0, 255, 255)
    sweep_step = st.number_input("Sweep step", 1, 255, 15)
    sweep_hold = st.number_input("Hold per step (seconds)", 1, 300, 5)
    if st.button("Start PWM sweep", use_container_width=True):
        send_command(f"SWEEP {sweep_start} {sweep_end} {sweep_step} {sweep_hold}")

    ramp_start = st.number_input("Ramp start PWM", 0, 255, 80)
    ramp_end = st.number_input("Ramp end PWM", 0, 255, 220)
    ramp_duration = st.number_input("Ramp duration (seconds)", 1, 600, 10)
    if st.button("Start acceleration ramp", use_container_width=True):
        send_command(f"RAMP {ramp_start} {ramp_end} {ramp_duration}")

    if st.button("Abort test", use_container_width=True):
        send_command("ABORT")


@st.fragment(run_every="1s")
def live_dashboard():
    # Drain all MQTT messages received since the previous refresh.
    while True:
        try:
            topic, payload = messages.get_nowait()
        except queue.Empty:
            break

        if topic == TOPIC_STATUS:
            st.session_state.status = payload
        elif topic == TOPIC_TELEMETRY:
            st.session_state.latest = payload
            h = st.session_state.history
            h["time"].append(payload.get("time_ms", len(h["time"])))
            for key in ("rpm", "pwm", "x_rms", "y_rms", "z_rms", "total_rms"):
                h[key].append(payload.get(key, 0))

    latest = st.session_state.latest
    status = st.session_state.status

    mqtt_state = "Connected" if client.is_connected() else "Disconnected"
    st.caption(f"MQTT broker: {BROKER_HOST}:{BROKER_PORT} · Connection: **{mqtt_state}**")

    if not latest:
        st.info("Waiting for ESP32 telemetry. Check Wi-Fi, broker IP, and MQTT topics.")
        return

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Motor PWM", latest.get("pwm", 0))
    c2.metric("RPM", f"{latest.get('rpm', 0):.1f}")
    c3.metric("Total vibration RMS", f"{latest.get('total_rms', 0):.2f}")
    c4.metric("Operating mode", latest.get("mode", "--"))

    st.subheader("Vibration RMS by axis")
    v1, v2, v3 = st.columns(3)
    v1.metric("X RMS", f"{latest.get('x_rms', 0):.2f}")
    v2.metric("Y RMS", f"{latest.get('y_rms', 0):.2f}")
    v3.metric("Z RMS", f"{latest.get('z_rms', 0):.2f}")

    st.subheader("Peak-to-peak values")
    p1, p2, p3 = st.columns(3)
    p1.metric("X P2P", latest.get("x_p2p", 0))
    p2.metric("Y P2P", latest.get("y_p2p", 0))
    p3.metric("Z P2P", latest.get("z_p2p", 0))

    st.subheader("Live trends")
    h = st.session_state.history
    chart_data = {
        "RPM": list(h["rpm"]),
        "PWM": list(h["pwm"]),
    }
    st.line_chart(chart_data, height=220)
    vibration_data = {
        "X RMS": list(h["x_rms"]),
        "Y RMS": list(h["y_rms"]),
        "Z RMS": list(h["z_rms"]),
        "Total RMS": list(h["total_rms"]),
    }
    st.line_chart(vibration_data, height=260)

    with st.expander("Latest MQTT payloads"):
        st.json({"telemetry": latest, "status": status})


live_dashboard()
