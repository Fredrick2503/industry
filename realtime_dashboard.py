import json
import queue
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from pathlib import Path
import numpy as np
import pandas as pd
import paho.mqtt.client as mqtt
import streamlit as st

from ui_components import (
    CUSTOM_CSS,
    render_header,
    render_kpi_card,
    render_sidebar_section,
    render_sidebar_row,
)


BROKER_HOST = "10.67.253.201"
BROKER_PORT = 1883
TOPIC_TELEMETRY = "motor/telemetry"
TOPIC_COMMAND = "motor/command"
TOPIC_STATUS = "motor/status"
DATA_DIR = Path("data")

messages = queue.Queue()

ALERT_THRESHOLDS = {
    "total_rms": 100.0,
    "rpm_max": 5000,
    "pwm_max": 255,
    "vibration_spike": 50.0,
}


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
    client = mqtt.Client(client_id="motor_realtime_dashboard")
    client.on_connect = on_connect
    client.on_message = on_message
    client.connect_async(BROKER_HOST, BROKER_PORT, keepalive=60)
    client.loop_start()
    return client


@st.cache_data(ttl=5)
def load_historical_data():
    csv_files = sorted(DATA_DIR.glob("motor_data_*.csv"))
    if not csv_files:
        return pd.DataFrame()
    dfs = []
    for f in csv_files[-7:]:
        try:
            df = pd.read_csv(f)
            dfs.append(df)
        except Exception:
            continue
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)


def compute_fft(data, sample_rate=2.0):
    if len(data) < 10:
        return np.array([]), np.array([])
    n = len(data)
    yf = np.fft.rfft(data - np.mean(data))
    xf = np.fft.rfftfreq(n, 1.0 / sample_rate)
    return xf, np.abs(yf)


def moving_average(data, window=10):
    if len(data) < window:
        return list(data)
    return np.convolve(data, np.ones(window)/window, mode='valid').tolist()


def detect_spikes(data, threshold=3.0):
    if len(data) < 5:
        return []
    arr = np.array(data)
    mean = np.mean(arr)
    std = np.std(arr)
    if std == 0:
        return []
    z_scores = np.abs((arr - mean) / std)
    return np.where(z_scores > threshold)[0].tolist()


st.set_page_config(page_title="Motor Monitoring System | Industrial SCADA", page_icon="⚙️", layout="wide")
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

client = mqtt_client_resource()

if "history" not in st.session_state:
    st.session_state.history = {
        "time": deque(maxlen=600),
        "rpm": deque(maxlen=600),
        "pwm": deque(maxlen=600),
        "x_rms": deque(maxlen=600),
        "y_rms": deque(maxlen=600),
        "z_rms": deque(maxlen=600),
        "total_rms": deque(maxlen=600),
        "x_mean": deque(maxlen=600),
        "y_mean": deque(maxlen=600),
        "z_mean": deque(maxlen=600),
        "x_p2p": deque(maxlen=600),
        "y_p2p": deque(maxlen=600),
        "z_p2p": deque(maxlen=600),
    }
if "latest" not in st.session_state:
    st.session_state.latest = {}
if "status" not in st.session_state:
    st.session_state.status = {}
if "data_count" not in st.session_state:
    st.session_state.data_count = 0
if "alerts" not in st.session_state:
    st.session_state.alerts = deque(maxlen=50)
if "session_start" not in st.session_state:
    st.session_state.session_start = time.time()


def send_command(command: str):
    if client.is_connected():
        client.publish(TOPIC_COMMAND, command)
        st.toast(f"Sent: {command}")
    else:
        st.error("MQTT is disconnected. Check Mosquitto and broker settings.")


def check_alerts(latest, history):
    alerts = []
    total_rms = latest.get("total_rms", 0)
    rpm = latest.get("rpm", 0)
    pwm = latest.get("pwm", 0)

    if total_rms > ALERT_THRESHOLDS["total_rms"]:
        alerts.append(f"⚠️ HIGH VIBRATION: Total RMS {total_rms:.1f} > {ALERT_THRESHOLDS['total_rms']}")
    if rpm > ALERT_THRESHOLDS["rpm_max"]:
        alerts.append(f"⚠️ HIGH RPM: {rpm:.0f} > {ALERT_THRESHOLDS['rpm_max']}")
    if pwm > ALERT_THRESHOLDS["pwm_max"]:
        alerts.append(f"⚠️ PWM LIMIT: {pwm} > {ALERT_THRESHOLDS['pwm_max']}")

    if len(history["total_rms"]) > 10:
        recent = list(history["total_rms"])[-10:]
        if max(recent) - min(recent) > ALERT_THRESHOLDS["vibration_spike"]:
            alerts.append(f"⚠️ VIBRATION SPIKE: Δ{max(recent)-min(recent):.1f}")

    for alert in alerts:
        if alert not in st.session_state.alerts:
            st.session_state.alerts.appendleft(f"[{datetime.now().strftime('%H:%M:%S')}] {alert}")


with st.sidebar:
    # 1. SYSTEM
    st.markdown(render_sidebar_section("SYSTEM", "⚙️"), unsafe_allow_html=True)
    st.caption("Active Mode: **Live Operational SCADA**")

    # 2. MOTOR CONTROL
    st.markdown(render_sidebar_section("MOTOR CONTROL", "⚡"), unsafe_allow_html=True)
    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("START", type="primary", use_container_width=True):
            send_command("START")
    with col_b:
        if st.button("STOP", type="secondary", use_container_width=True):
            send_command("STOP")

    speed = st.slider("Motor PWM (0-255)", min_value=0, max_value=255, value=150)
    if st.button("Set Speed", use_container_width=True):
        send_command(f"SPEED {speed}")

    st.markdown("<div style='height: 4px;'></div>", unsafe_allow_html=True)
    col_dir_a, col_dir_b = st.columns(2)
    with col_dir_a:
        if st.button("Forward (FWD)", use_container_width=True):
            send_command("DIR FWD")
    with col_dir_b:
        if st.button("Reverse (REV)", use_container_width=True):
            send_command("DIR REV")

    st.markdown("<div style='height: 6px;'></div>", unsafe_allow_html=True)
    with st.expander("Automated Tests (Sweep / Ramp)", expanded=False):
        sweep_start = st.number_input("Sweep start PWM", 0, 255, 80)
        sweep_end = st.number_input("Sweep end PWM", 0, 255, 255)
        sweep_step = st.number_input("Sweep step", 1, 255, 15)
        sweep_hold = st.number_input("Hold per step (seconds)", 1, 300, 5)
        if st.button("Start PWM sweep", use_container_width=True):
            send_command(f"SWEEP {sweep_start} {sweep_end} {sweep_step} {sweep_hold}")

        st.divider()
        ramp_start = st.number_input("Ramp start PWM", 0, 255, 80)
        ramp_end = st.number_input("Ramp end PWM", 0, 255, 220)
        ramp_duration = st.number_input("Ramp duration (seconds)", 1, 600, 10)
        if st.button("Start acceleration ramp", use_container_width=True):
            send_command(f"RAMP {ramp_start} {ramp_end} {ramp_duration}")

        st.divider()
        if st.button("Abort test", use_container_width=True):
            send_command("ABORT")

    # 3. MONITORING & THRESHOLDS
    st.markdown(render_sidebar_section("MONITORING", "📡"), unsafe_allow_html=True)
    with st.expander("Alert Thresholds", expanded=False):
        ALERT_THRESHOLDS["total_rms"] = st.number_input("Max Total RMS", 0.0, 500.0, ALERT_THRESHOLDS["total_rms"])
        ALERT_THRESHOLDS["rpm_max"] = st.number_input("Max RPM", 0, 10000, ALERT_THRESHOLDS["rpm_max"])
        ALERT_THRESHOLDS["vibration_spike"] = st.number_input("Vibration Spike Δ", 0.0, 200.0, ALERT_THRESHOLDS["vibration_spike"])

    hist_data = load_historical_data()
    if not hist_data.empty:
        csv = hist_data.to_csv(index=False)
        st.download_button(
            "📥 Download Telemetry (7D)",
            csv,
            f"motor_data_{datetime.now().strftime('%Y%m%d')}.csv",
            "text/csv",
            use_container_width=True,
        )
        st.caption(f"Historical records: {len(hist_data):,}")
    else:
        st.caption("No historical data found")

    # 4. SYSTEM INFORMATION
    st.markdown(render_sidebar_section("SYSTEM INFORMATION", "ℹ️"), unsafe_allow_html=True)
    mqtt_state = "Connected" if client.is_connected() else "Disconnected"
    session_duration = int(time.time() - st.session_state.session_start)
    
    st.markdown(render_sidebar_row("MQTT Broker", f"{BROKER_HOST}:{BROKER_PORT}"), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Broker Status", mqtt_state), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Data Points", f"{st.session_state.data_count:,}"), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Session Uptime", f"{session_duration//60}m {session_duration%60}s"), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Hardware", "ESP32 + GY-61 + L298N"), unsafe_allow_html=True)


@st.fragment(run_every="500ms")
def live_dashboard():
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
            h["rpm"].append(payload.get("rpm", 0))
            h["pwm"].append(payload.get("pwm", 0))
            h["x_rms"].append(payload.get("x_rms", 0))
            h["y_rms"].append(payload.get("y_rms", 0))
            h["z_rms"].append(payload.get("z_rms", 0))
            h["total_rms"].append(payload.get("total_rms", 0))
            h["x_mean"].append(payload.get("x_mean", 0))
            h["y_mean"].append(payload.get("y_mean", 0))
            h["z_mean"].append(payload.get("z_mean", 0))
            h["x_p2p"].append(payload.get("x_p2p", 0))
            h["y_p2p"].append(payload.get("y_p2p", 0))
            h["z_p2p"].append(payload.get("z_p2p", 0))
            st.session_state.data_count += 1

    latest = st.session_state.latest
    status = st.session_state.status
    h = st.session_state.history

    check_alerts(latest, h)

    # Render Modern SCADA Header
    header_html = render_header(
        title="MOTOR MONITORING SYSTEM",
        subtitle="Industrial IoT · Predictive Maintenance",
        mqtt_connected=client.is_connected(),
        broker_info=f"{BROKER_HOST}:{BROKER_PORT}",
        mode=latest.get("mode", status.get("mode", "--")),
        motor_running=status.get("motor_running", False) if status else (latest.get("pwm", 0) > 0),
        last_timestamp=datetime.now().strftime("%H:%M:%S") if latest else "--"
    )
    st.markdown(header_html, unsafe_allow_html=True)

    if not latest:
        st.info("Waiting for ESP32 telemetry. Check Wi-Fi, broker IP, and MQTT topics.")
        return

    if st.session_state.alerts:
        with st.container():
            for alert in list(st.session_state.alerts)[:3]:
                st.markdown(f'<div class="scada-alert-box">{alert}</div>', unsafe_allow_html=True)

    # Clean Horizontal SCADA KPI Section
    kpi1, kpi2, kpi3, kpi4 = st.columns(4)
    with kpi1:
        is_running = status.get("motor_running", False) if status else (latest.get("pwm", 0) > 0)
        direction_val = latest.get("direction", status.get("direction", "FWD"))
        state_badge = "RUNNING" if is_running else "STOPPED"
        state_type = "teal" if is_running else "red"
        st.markdown(render_kpi_card(
            label="Motor State",
            value=state_badge,
            unit="",
            subtext=f"Direction: {direction_val} · Mode: {latest.get('mode', '--')}",
            badge=direction_val,
            badge_type="blue" if direction_val == "FWD" else "amber"
        ), unsafe_allow_html=True)

    with kpi2:
        current_rpm = latest.get('rpm', 0.0)
        rpm_badge_type = "teal" if current_rpm < 4500 else ("amber" if current_rpm < 5200 else "red")
        st.markdown(render_kpi_card(
            label="Rotational Speed",
            value=f"{current_rpm:,.0f}",
            unit="RPM",
            subtext="Optical IR Pulse Sensor",
            badge="ACTIVE" if current_rpm > 0 else "IDLE",
            badge_type=rpm_badge_type
        ), unsafe_allow_html=True)

    with kpi3:
        total_rms = latest.get('total_rms', 0.0)
        rms_badge_type = "teal" if total_rms < 100 else ("amber" if total_rms < 150 else "red")
        rms_status = "NORMAL" if total_rms < 100 else ("ELEVATED" if total_rms < 150 else "WARNING")
        st.markdown(render_kpi_card(
            label="Total Vibration RMS",
            value=f"{total_rms:.2f}",
            unit="RMS",
            subtext=f"GY-61 Tri-axial Vector · Status: {rms_status}",
            badge=rms_status,
            badge_type=rms_badge_type
        ), unsafe_allow_html=True)

    with kpi4:
        pwm_val = latest.get("pwm", 0)
        duty_pct = (pwm_val / 255.0) * 100
        st.markdown(render_kpi_card(
            label="Commanded PWM",
            value=f"{pwm_val}",
            unit=f"/ 255",
            subtext=f"Output Duty: {duty_pct:.1f}% · L298N",
            badge=f"{duty_pct:.0f}%",
            badge_type="blue"
        ), unsafe_allow_html=True)

    tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
        "Overview", "Vibration Analysis", "RPM & Speed", "Frequency Domain", 
        "Correlations", "Health Monitor", "Raw Data"
    ])

    with tab1:
        st.markdown('<div class="section-title">Tri-Axial Vibration Breakdown</div>', unsafe_allow_html=True)
        v1, v2, v3 = st.columns(3)
        v1.metric("X-Axis Vibration RMS", f"{latest.get('x_rms', 0):.2f}", delta=f"{latest.get('x_rms', 0) - np.mean(list(h['x_rms'])[-10:]):.2f}" if len(h['x_rms']) > 10 else None)
        v2.metric("Y-Axis Vibration RMS", f"{latest.get('y_rms', 0):.2f}", delta=f"{latest.get('y_rms', 0) - np.mean(list(h['y_rms'])[-10:]):.2f}" if len(h['y_rms']) > 10 else None)
        v3.metric("Z-Axis Vibration RMS", f"{latest.get('z_rms', 0):.2f}", delta=f"{latest.get('z_rms', 0) - np.mean(list(h['z_rms'])[-10:]):.2f}" if len(h['z_rms']) > 10 else None)

        st.markdown('<div class="section-title">Peak-to-Peak Excursions</div>', unsafe_allow_html=True)
        p1, p2, p3 = st.columns(3)
        p1.metric("X Peak-to-Peak", latest.get("x_p2p", 0))
        p2.metric("Y Peak-to-Peak", latest.get("y_p2p", 0))
        p3.metric("Z Peak-to-Peak", latest.get("z_p2p", 0))

        st.markdown('<div class="section-title">ADC Mean Baselines</div>', unsafe_allow_html=True)
        m1, m2, m3 = st.columns(3)
        m1.metric("X Mean", f"{latest.get('x_mean', 0):.1f}")
        m2.metric("Y Mean", f"{latest.get('y_mean', 0):.1f}")
        m3.metric("Z Mean", f"{latest.get('z_mean', 0):.1f}")

    with tab2:
        st.subheader("Live vibration trends")
        vibration_data = {
            "X RMS": list(h["x_rms"]),
            "Y RMS": list(h["y_rms"]),
            "Z RMS": list(h["z_rms"]),
            "Total RMS": list(h["total_rms"]),
        }
        st.line_chart(vibration_data, height=300)

        if len(h["total_rms"]) > 20:
            st.subheader("Moving averages (window=10)")
            ma_data = {
                "X RMS MA": moving_average(list(h["x_rms"]), 10),
                "Y RMS MA": moving_average(list(h["y_rms"]), 10),
                "Z RMS MA": moving_average(list(h["z_rms"]), 10),
                "Total RMS MA": moving_average(list(h["total_rms"]), 10),
            }
            st.line_chart(ma_data, height=250)

        st.subheader("Peak-to-peak trends")
        p2p_data = {
            "X P2P": list(h["x_p2p"]),
            "Y P2P": list(h["y_p2p"]),
            "Z P2P": list(h["z_p2p"]),
        }
        st.line_chart(p2p_data, height=250)

        st.subheader("Vibration distribution (session)")
        vib_dist = pd.DataFrame({
            "X RMS": list(h["x_rms"]),
            "Y RMS": list(h["y_rms"]),
            "Z RMS": list(h["z_rms"]),
            "Total RMS": list(h["total_rms"]),
        })
        st.bar_chart(vib_dist.apply(lambda x: x.value_counts(bins=20).sort_index()).fillna(0), height=250)

    with tab3:
        st.subheader("RPM & PWM trends")
        motor_data = {
            "RPM": list(h["rpm"]),
            "PWM": list(h["pwm"]),
        }
        st.line_chart(motor_data, height=300)

        col1, col2 = st.columns(2)
        with col1:
            st.subheader("RPM distribution")
            if len(h["rpm"]) > 1:
                rpm_series = pd.Series(list(h["rpm"]))
                st.bar_chart(rpm_series.value_counts(bins=20).sort_index(), height=250)
        with col2:
            st.subheader("PWM distribution")
            if len(h["pwm"]) > 1:
                pwm_series = pd.Series(list(h["pwm"]))
                st.bar_chart(pwm_series.value_counts(bins=20).sort_index(), height=250)

        if len(h["rpm"]) > 10 and len(h["pwm"]) > 10:
            st.subheader("RPM vs PWM correlation")
            corr_df = pd.DataFrame({"RPM": list(h["rpm"]), "PWM": list(h["pwm"])})
            st.scatter_chart(corr_df, x="PWM", y="RPM", height=250)

        if len(h["rpm"]) > 5:
            st.subheader("RPM acceleration")
            rpm_vals = list(h["rpm"])
            accel = np.diff(rpm_vals).tolist()
            st.line_chart({"RPM/s": accel}, height=200)

    with tab4:
        st.subheader("Frequency Domain Analysis (FFT)")
        sample_rate = 2.0

        if len(h["total_rms"]) > 30:
            for axis_name, axis_key in [("Total RMS", "total_rms"), ("X RMS", "x_rms"), ("Y RMS", "y_rms"), ("Z RMS", "z_rms")]:
                data = list(h[axis_key])[-128:]
                freqs, magnitudes = compute_fft(data, sample_rate)
                if len(freqs) > 0:
                    fft_df = pd.DataFrame({"Frequency (Hz)": freqs, "Magnitude": magnitudes})
                    st.write(f"**{axis_name} Spectrum**")
                    st.line_chart(fft_df.set_index("Frequency (Hz)"), height=200)

        st.subheader("Dominant frequencies")
        if len(h["total_rms"]) > 30:
            data = list(h["total_rms"])[-128:]
            freqs, magnitudes = compute_fft(data, sample_rate)
            if len(magnitudes) > 5:
                peak_idx = np.argmax(magnitudes[1:]) + 1
                dominant_freq = freqs[peak_idx]
                st.metric("Dominant vibration frequency", f"{dominant_freq:.2f} Hz")

    with tab5:
        st.subheader("Cross-correlations")
        if len(h["total_rms"]) > 20:
            corr_matrix = pd.DataFrame({
                "Total RMS": list(h["total_rms"]),
                "RPM": list(h["rpm"]),
                "PWM": list(h["pwm"]),
                "X RMS": list(h["x_rms"]),
                "Y RMS": list(h["y_rms"]),
                "Z RMS": list(h["z_rms"]),
            }).corr()
            st.dataframe(corr_matrix.style.background_gradient(cmap='RdBu', vmin=-1, vmax=1), use_container_width=True)

        st.subheader("Vibration vs RPM (scatter)")
        if len(h["total_rms"]) > 10 and len(h["rpm"]) > 10:
            scatter_df = pd.DataFrame({
                "Total RMS": list(h["total_rms"]),
                "RPM": list(h["rpm"]),
                "PWM": list(h["pwm"]),
            })
            st.scatter_chart(scatter_df, x="RPM", y="Total RMS", color="PWM", height=300)

        st.subheader("Axis correlation")
        if len(h["x_rms"]) > 10:
            axis_df = pd.DataFrame({
                "X RMS": list(h["x_rms"]),
                "Y RMS": list(h["y_rms"]),
                "Z RMS": list(h["z_rms"]),
            })
            st.scatter_chart(axis_df, x="X RMS", y="Y RMS", height=250)
            st.scatter_chart(axis_df, x="X RMS", y="Z RMS", height=250)

    with tab6:
        st.subheader("Motor Health Indicators")
        
        health_col1, health_col2, health_col3, health_col4 = st.columns(4)
        
        if len(h["total_rms"]) > 10:
            vib_trend = np.polyfit(range(len(h["total_rms"])), list(h["total_rms"]), 1)[0]
            health_col1.metric("Vibration Trend", "↑ Increasing" if vib_trend > 0.1 else "↓ Decreasing" if vib_trend < -0.1 else "→ Stable", f"{vib_trend:.3f}/sample")
        
        if len(h["rpm"]) > 10:
            rpm_stability = 1.0 - (np.std(list(h["rpm"])[-20:]) / (np.mean(list(h["rpm"])[-20:]) + 1))
            health_col2.metric("RPM Stability", f"{rpm_stability*100:.1f}%")
        
        if len(h["total_rms"]) > 10:
            vib_ratio = np.mean(list(h["total_rms"])[-10:]) / (np.mean(list(h["total_rms"])[-50:-10]) + 1) if len(h["total_rms"]) > 50 else 1.0
            health_col3.metric("Recent/Historic Vibration", f"{vib_ratio:.2f}x")
        
        alert_count = len([a for a in st.session_state.alerts if "VIBRATION" in a or "RPM" in a])
        health_col4.metric("Recent Alerts", alert_count)

        st.divider()
        
        st.subheader("Statistical Process Control")
        if len(h["total_rms"]) > 30:
            data = list(h["total_rms"])
            mean_val = np.mean(data)
            std_val = np.std(data)
            ucl = mean_val + 3 * std_val
            lcl = max(0, mean_val - 3 * std_val)
            
            spc_df = pd.DataFrame({
                "Value": data,
                "Mean": [mean_val] * len(data),
                "UCL": [ucl] * len(data),
                "LCL": [lcl] * len(data),
            })
            st.line_chart(spc_df, height=300)
            st.caption(f"Mean: {mean_val:.2f} | UCL: {ucl:.2f} | LCL: {lcl:.2f} | σ: {std_val:.2f}")

        st.divider()
        
        st.subheader("Session Summary")
        if len(h["total_rms"]) > 1:
            summary = {
                "Metric": ["Total RMS", "X RMS", "Y RMS", "Z RMS", "RPM", "PWM"],
                "Current": [
                    latest.get("total_rms", 0),
                    latest.get("x_rms", 0),
                    latest.get("y_rms", 0),
                    latest.get("z_rms", 0),
                    latest.get("rpm", 0),
                    latest.get("pwm", 0),
                ],
                "Min": [
                    min(h["total_rms"]),
                    min(h["x_rms"]),
                    min(h["y_rms"]),
                    min(h["z_rms"]),
                    min(h["rpm"]),
                    min(h["pwm"]),
                ],
                "Max": [
                    max(h["total_rms"]),
                    max(h["x_rms"]),
                    max(h["y_rms"]),
                    max(h["z_rms"]),
                    max(h["rpm"]),
                    max(h["pwm"]),
                ],
                "Mean": [
                    np.mean(list(h["total_rms"])),
                    np.mean(list(h["x_rms"])),
                    np.mean(list(h["y_rms"])),
                    np.mean(list(h["z_rms"])),
                    np.mean(list(h["rpm"])),
                    np.mean(list(h["pwm"])),
                ],
                "Std Dev": [
                    np.std(list(h["total_rms"])),
                    np.std(list(h["x_rms"])),
                    np.std(list(h["y_rms"])),
                    np.std(list(h["z_rms"])),
                    np.std(list(h["rpm"])),
                    np.std(list(h["pwm"])),
                ],
            }
            st.dataframe(pd.DataFrame(summary), use_container_width=True)

    with tab7:
        st.subheader("Latest MQTT payloads")
        st.json({"telemetry": latest, "status": status})

        st.subheader("Historical data preview")
        hist = load_historical_data()
        if not hist.empty:
            st.dataframe(hist.tail(20), use_container_width=True)
        else:
            st.info("No historical CSV data found")


live_dashboard()