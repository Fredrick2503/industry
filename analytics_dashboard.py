import io
from pathlib import Path
from datetime import datetime, timedelta
import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import streamlit as st

from ui_components import (
    CUSTOM_CSS,
    render_historical_header,
    render_kpi_card,
    render_sidebar_section,
    render_sidebar_row,
    get_plotly_dark_layout,
)

st.set_page_config(
    page_title="Motor Analytics | Industrial SCADA",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded"
)
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

DATA_DIR = Path("data")

# ---------------------------------------------------------
# DATA INGESTION & CACHING
# ---------------------------------------------------------
@st.cache_data
def discover_datasets():
    """Finds all CSV files in the data directory."""
    if not DATA_DIR.exists():
        return []
    return sorted(list(DATA_DIR.glob("motor_data_*.csv")), reverse=True)


@st.cache_data
def load_csv_data(file_path: str):
    """Loads a single CSV dataset, enforces types, and parses timestamps."""
    p = Path(file_path)
    if not p.exists():
        return pd.DataFrame()
    df = pd.read_csv(p)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp").reset_index(drop=True)
    
    # Ensure boolean running state
    if "motor_running" in df.columns:
        df["motor_running"] = df["motor_running"].astype(bool)
    else:
        df["motor_running"] = df["pwm"] > 0
        
    # Derived convenience columns
    df["date"] = df["timestamp"].dt.date
    df["time_str"] = df["timestamp"].dt.strftime("%H:%M:%S")
    return df


# ---------------------------------------------------------
# DATASET SELECTION & SIDEBAR NAVIGATION
# ---------------------------------------------------------
available_files = discover_datasets()

with st.sidebar:
    st.markdown(render_sidebar_section("SYSTEM", "⚙️"), unsafe_allow_html=True)
    st.caption("Active Module: **Historical IoT Analytics**")
    
    # Dataset Selector
    if not available_files:
        st.error("No telemetry CSV files found in data/ directory.")
        st.stop()
    elif len(available_files) == 1:
        selected_file_path = available_files[0]
        st.info(f"📂 Dataset: **{selected_file_path.name}**")
    else:
        file_map = {f.name: f for f in available_files}
        chosen_name = st.selectbox("Select Telemetry Dataset", options=list(file_map.keys()), index=0)
        selected_file_path = file_map[chosen_name]

# Load Data
raw_df = load_csv_data(str(selected_file_path))
if raw_df.empty:
    st.error(f"The selected dataset {selected_file_path.name} contains no valid records.")
    st.stop()

# Compute Dataset Overview Metadata
min_time = raw_df["timestamp"].min()
max_time = raw_df["timestamp"].max()
duration = max_time - min_time
total_seconds = max(1, duration.total_seconds())
duration_str = f"{int(total_seconds // 60)}m {int(total_seconds % 60)}s"

# Compute reliable sampling rate
if len(raw_df) > 1:
    median_interval = raw_df["timestamp"].diff().dt.total_seconds().median()
    sample_rate_str = f"~{1.0/median_interval:.1f} Hz (Δ {median_interval:.2f}s)" if median_interval > 0 else "N/A"
else:
    sample_rate_str = "N/A"

# ---------------------------------------------------------
# SIDEBAR GLOBAL FILTERS
# ---------------------------------------------------------
with st.sidebar:
    st.markdown(render_sidebar_section("GLOBAL FILTERS", "🔍"), unsafe_allow_html=True)
    
    # 1. Reset Filters Button
    if st.button("🔄 Reset All Filters", use_container_width=True):
        st.session_state["filter_state"] = "All"
        st.session_state["filter_mode"] = sorted(raw_df["mode"].dropna().unique().tolist())
        st.session_state["filter_dir"] = "All"
        st.session_state["filter_pwm"] = (0, 255)
        st.session_state["time_range_slider"] = (min_time.to_pydatetime(), max_time.to_pydatetime())
        st.rerun()

    # 2. Time Range Filter
    time_min_dt = min_time.to_pydatetime()
    time_max_dt = max_time.to_pydatetime()
    
    if time_min_dt < time_max_dt:
        selected_time_range = st.slider(
            "Time Window",
            min_value=time_min_dt,
            max_value=time_max_dt,
            value=(time_min_dt, time_max_dt),
            format="HH:mm:ss",
            key="time_range_slider"
        )
    else:
        selected_time_range = (time_min_dt, time_max_dt)

    # 3. Motor State Filter
    state_options = ["All", "Running Only", "Stopped Only"]
    selected_state = st.radio("Motor State", options=state_options, index=0, key="filter_state")

    # 4. Operating Mode Filter
    all_modes = sorted(raw_df["mode"].dropna().unique().tolist())
    selected_modes = st.multiselect("Operating Mode", options=all_modes, default=all_modes, key="filter_mode")

    # 5. Motor Direction Filter
    dir_options = ["All", "Forward (FWD)", "Reverse (REV)"]
    selected_direction = st.radio("Direction", options=dir_options, index=0, key="filter_dir")

    # 6. Commanded PWM Range Slider
    min_pwm = int(raw_df["pwm"].min())
    max_pwm = int(raw_df["pwm"].max())
    selected_pwm_range = st.slider(
        "PWM Range",
        min_value=0,
        max_value=255,
        value=(min_pwm, max_pwm),
        key="filter_pwm"
    )

    # Sidebar Dataset Diagnostics
    st.markdown(render_sidebar_section("DATASET OVERVIEW", "📁"), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("File Name", selected_file_path.name), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Raw Records", f"{len(raw_df):,}"), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Time Span", duration_str), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Sampling Info", sample_rate_str), unsafe_allow_html=True)
    st.markdown(render_sidebar_row("Hardware", "ESP32 + GY-61 + L298N"), unsafe_allow_html=True)

# ---------------------------------------------------------
# APPLY FILTERS
# ---------------------------------------------------------
filtered_df = raw_df.copy()

# Time filtering
filtered_df = filtered_df[
    (filtered_df["timestamp"] >= pd.to_datetime(selected_time_range[0])) &
    (filtered_df["timestamp"] <= pd.to_datetime(selected_time_range[1]))
]

# Motor state filtering
if selected_state == "Running Only":
    filtered_df = filtered_df[filtered_df["motor_running"] == True]
elif selected_state == "Stopped Only":
    filtered_df = filtered_df[filtered_df["motor_running"] == False]

# Mode filtering
if selected_modes:
    filtered_df = filtered_df[filtered_df["mode"].isin(selected_modes)]
else:
    filtered_df = filtered_df.iloc[0:0]

# Direction filtering
if selected_direction == "Forward (FWD)":
    filtered_df = filtered_df[filtered_df["direction"] == "FWD"]
elif selected_direction == "Reverse (REV)":
    filtered_df = filtered_df[filtered_df["direction"] == "REV"]

# PWM range filtering
filtered_df = filtered_df[
    (filtered_df["pwm"] >= selected_pwm_range[0]) &
    (filtered_df["pwm"] <= selected_pwm_range[1])
]

# ---------------------------------------------------------
# RENDER HEADER (Historical SCADA Header)
# ---------------------------------------------------------
st.markdown(render_historical_header(
    title="MOTOR ANALYTICS",
    subtitle="Historical Performance & Vibration Analysis",
    filename=selected_file_path.name,
    records_count=len(filtered_df),
    start_time=min_time.strftime("%H:%M:%S"),
    end_time=max_time.strftime("%H:%M:%S"),
    duration_str=duration_str,
    sample_rate_str=sample_rate_str
), unsafe_allow_html=True)

# Empty State Check
if filtered_df.empty:
    st.warning("⚠️ No telemetry records match your current filter selection. Please broaden your filters or click **Reset All Filters** in the sidebar.")
    st.stop()

# ---------------------------------------------------------
# KPI CARDS ROW (6 Dynamic Metrics)
# ---------------------------------------------------------
kpi_cols = st.columns(6)

filtered_count = len(filtered_df)
avg_rpm = filtered_df["rpm"].mean()
avg_rms = filtered_df["total_rms"].mean()
max_rms = filtered_df["total_rms"].max()
running_pct = (filtered_df["motor_running"].mean() * 100)
avg_pwm = filtered_df["pwm"].mean()

with kpi_cols[0]:
    st.markdown(render_kpi_card(
        label="Total Records",
        value=f"{filtered_count:,}",
        unit="samples",
        subtext=f"{(filtered_count/len(raw_df))*100:.1f}% of full file",
        badge="FILTERED",
        badge_type="teal"
    ), unsafe_allow_html=True)

with kpi_cols[1]:
    st.markdown(render_kpi_card(
        label="Average RPM",
        value=f"{avg_rpm:,.0f}",
        unit="RPM",
        subtext=f"Max: {filtered_df['rpm'].max():,.0f} RPM",
        badge="SPEED",
        badge_type="teal" if avg_rpm > 0 else "blue"
    ), unsafe_allow_html=True)

with kpi_cols[2]:
    st.markdown(render_kpi_card(
        label="Average Total RMS",
        value=f"{avg_rms:.2f}",
        unit="RMS",
        subtext=f"Std Dev: ±{filtered_df['total_rms'].std():.2f}",
        badge="VIBRATION",
        badge_type="teal" if avg_rms < 120 else "amber"
    ), unsafe_allow_html=True)

with kpi_cols[3]:
    st.markdown(render_kpi_card(
        label="Maximum Vibration",
        value=f"{max_rms:.2f}",
        unit="RMS",
        subtext="Peak Vector Excursion",
        badge="PEAK",
        badge_type="red" if max_rms > 200 else "amber"
    ), unsafe_allow_html=True)

with kpi_cols[4]:
    st.markdown(render_kpi_card(
        label="Motor Running",
        value=f"{running_pct:.1f}%",
        unit="Duty",
        subtext=f"{filtered_df['motor_running'].sum():,} Active Samples",
        badge="DUTY",
        badge_type="teal" if running_pct > 30 else "blue"
    ), unsafe_allow_html=True)

with kpi_cols[5]:
    st.markdown(render_kpi_card(
        label="Average PWM",
        value=f"{avg_pwm:.1f}",
        unit="/ 255",
        subtext=f"Duty: {(avg_pwm/255)*100:.1f}% drive",
        badge="DRIVE",
        badge_type="blue"
    ), unsafe_allow_html=True)


# ---------------------------------------------------------
# ANALYTICS TABS
# ---------------------------------------------------------
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Overview",
    "🌊 Vibration Analysis",
    "⚡ RPM & Performance",
    "⚖️ Comparative Analysis",
    "🔬 Correlation & Insights",
    "📋 Data Explorer",
])

dark_layout = get_plotly_dark_layout()

# =========================================================
# TAB 1: OVERVIEW
# =========================================================
with tab1:
    st.markdown('<div class="section-title">Telemetry Time-Series & Operating Distributions</div>', unsafe_allow_html=True)
    
    col_t1, col_t2 = st.columns([2, 1])
    with col_t2:
        ma_window = st.slider("Moving Average Window (Samples)", min_value=1, max_value=50, value=10, key="ov_ma_slider")

    # A. RPM & PWM Over Time (Dual Axis)
    fig_rpm_pwm = make_subplots(specs=[[{"secondary_y": True}]])
    fig_rpm_pwm.add_trace(
        go.Scatter(
            x=filtered_df["timestamp"],
            y=filtered_df["rpm"],
            name="Rotational Speed (RPM)",
            mode="lines",
            line=dict(color="#00D4AA", width=2),
            hovertemplate="Time: %{x|%H:%M:%S}<br>RPM: %{y:.1f}<extra></extra>"
        ),
        secondary_y=False
    )
    fig_rpm_pwm.add_trace(
        go.Scatter(
            x=filtered_df["timestamp"],
            y=filtered_df["pwm"],
            name="Commanded PWM (0-255)",
            mode="lines",
            line=dict(color="#3B82F6", width=1.5, dash="dot"),
            hovertemplate="Time: %{x|%H:%M:%S}<br>PWM: %{y}<extra></extra>"
        ),
        secondary_y=True
    )
    fig_rpm_pwm.update_layout(
        **dark_layout,
        title="<b>RPM & Commanded PWM Over Time</b>",
        hovermode="x unified",
        height=380,
    )
    fig_rpm_pwm.update_yaxes(title_text="RPM", color="#00D4AA", secondary_y=False, gridcolor="#273240")
    fig_rpm_pwm.update_yaxes(title_text="PWM Duty (0-255)", color="#3B82F6", secondary_y=True, showgrid=False)
    st.plotly_chart(fig_rpm_pwm, use_container_width=True)

    # B. Total Vibration RMS Over Time (with configurable Moving Average)
    fig_rms = go.Figure()
    fig_rms.add_trace(go.Scatter(
        x=filtered_df["timestamp"],
        y=filtered_df["total_rms"],
        name="Total RMS (Measured)",
        mode="lines",
        line=dict(color="#94A3B8", width=1),
        hovertemplate="Time: %{x|%H:%M:%S}<br>Total RMS: %{y:.2f}<extra></extra>"
    ))
    if ma_window > 1 and len(filtered_df) >= ma_window:
        ma_vals = filtered_df["total_rms"].rolling(ma_window, center=True).mean()
        fig_rms.add_trace(go.Scatter(
            x=filtered_df["timestamp"],
            y=ma_vals,
            name=f"MA ({ma_window} samples)",
            mode="lines",
            line=dict(color="#F59E0B", width=2.5),
            hovertemplate="Time: %{x|%H:%M:%S}<br>MA RMS: %{y:.2f}<extra></extra>"
        ))
    
    # Reference experimental threshold line (non-standardized)
    fig_rms.add_hline(
        y=150.0,
        line_dash="dash",
        line_color="#EF4444",
        annotation_text="Experimental Warning Level (150 RMS)",
        annotation_position="bottom right",
        annotation_font_color="#EF4444"
    )
    fig_rms.update_layout(
        **dark_layout,
        title=f"<b>Total Vibration RMS Over Time</b> (with {ma_window}-Sample Trendline)",
        hovermode="x unified",
        height=340
    )
    fig_rms.update_yaxes(title_text="Total RMS")
    st.plotly_chart(fig_rms, use_container_width=True)

    # Distributions (State & Mode)
    dist_c1, dist_c2 = st.columns(2)
    with dist_c1:
        # C. Motor Operating State Distribution
        state_counts = filtered_df["motor_running"].map({True: "Running", False: "Stopped"}).value_counts()
        fig_state = px.pie(
            names=state_counts.index,
            values=state_counts.values,
            title="<b>Motor Operating State Distribution</b>",
            color=state_counts.index,
            color_discrete_map={"Running": "#00D4AA", "Stopped": "#273240"},
            hole=0.45
        )
        fig_state.update_layout(**dark_layout, height=300)
        st.plotly_chart(fig_state, use_container_width=True)

    with dist_c2:
        # D. Operating Mode Distribution
        mode_counts = filtered_df["mode"].value_counts()
        fig_mode = px.bar(
            x=mode_counts.index,
            y=mode_counts.values,
            labels={"x": "Operating Mode", "y": "Record Count"},
            title="<b>Operating Mode Distribution</b>",
            color=mode_counts.index,
            color_discrete_sequence=["#3B82F6", "#00D4AA", "#F59E0B"]
        )
        fig_mode.update_layout(**dark_layout, height=300, showlegend=False)
        st.plotly_chart(fig_mode, use_container_width=True)


# =========================================================
# TAB 2: VIBRATION ANALYSIS
# =========================================================
with tab2:
    st.markdown('<div class="section-title">Tri-Axial Vibration & Peak Dynamics (GY-61 Accelerometer)</div>', unsafe_allow_html=True)
    
    # A. X, Y, Z RMS Over Time
    fig_axes_rms = go.Figure()
    fig_axes_rms.add_trace(go.Scatter(
        x=filtered_df["timestamp"], y=filtered_df["x_rms"],
        name="X-Axis RMS", mode="lines", line=dict(color="#EF4444", width=1.5)
    ))
    fig_axes_rms.add_trace(go.Scatter(
        x=filtered_df["timestamp"], y=filtered_df["y_rms"],
        name="Y-Axis RMS", mode="lines", line=dict(color="#00D4AA", width=1.5)
    ))
    fig_axes_rms.add_trace(go.Scatter(
        x=filtered_df["timestamp"], y=filtered_df["z_rms"],
        name="Z-Axis RMS", mode="lines", line=dict(color="#3B82F6", width=1.5)
    ))
    fig_axes_rms.update_layout(
        **dark_layout,
        title="<b>Tri-Axial Vibration RMS Over Time (X, Y, Z)</b>",
        hovermode="x unified",
        height=360
    )
    fig_axes_rms.update_yaxes(title_text="Vibration RMS")
    st.plotly_chart(fig_axes_rms, use_container_width=True)

    vib_sub1, vib_sub2 = st.columns(2)
    with vib_sub1:
        # B. X, Y, Z Mean Analog Values Over Time
        fig_axes_mean = go.Figure()
        fig_axes_mean.add_trace(go.Scatter(
            x=filtered_df["timestamp"], y=filtered_df["x_mean"],
            name="X-Mean", mode="lines", line=dict(color="#EF4444", width=1.2)
        ))
        fig_axes_mean.add_trace(go.Scatter(
            x=filtered_df["timestamp"], y=filtered_df["y_mean"],
            name="Y-Mean", mode="lines", line=dict(color="#00D4AA", width=1.2)
        ))
        fig_axes_mean.add_trace(go.Scatter(
            x=filtered_df["timestamp"], y=filtered_df["z_mean"],
            name="Z-Mean", mode="lines", line=dict(color="#3B82F6", width=1.2)
        ))
        fig_axes_mean.update_layout(
            **dark_layout,
            title="<b>Analog ADC Mean Baselines Over Time</b>",
            hovermode="x unified",
            height=320
        )
        fig_axes_mean.update_yaxes(title_text="ADC Mean Value")
        st.plotly_chart(fig_axes_mean, use_container_width=True)

    with vib_sub2:
        # C. Axis RMS Comparison
        axis_means = pd.DataFrame({
            "Axis": ["X-Axis", "Y-Axis", "Z-Axis", "Vector Total"],
            "Average RMS": [
                filtered_df["x_rms"].mean(),
                filtered_df["y_rms"].mean(),
                filtered_df["z_rms"].mean(),
                filtered_df["total_rms"].mean()
            ]
        })
        fig_axis_bar = px.bar(
            axis_means,
            x="Axis",
            y="Average RMS",
            title="<b>Mean RMS Comparison Across Axes</b>",
            color="Axis",
            color_discrete_map={
                "X-Axis": "#EF4444",
                "Y-Axis": "#00D4AA",
                "Z-Axis": "#3B82F6",
                "Vector Total": "#F59E0B"
            },
            text_auto=".2f"
        )
        fig_axis_bar.update_layout(**dark_layout, height=320, showlegend=False)
        st.plotly_chart(fig_axis_bar, use_container_width=True)

    vib_sub3, vib_sub4 = st.columns(2)
    with vib_sub3:
        # D. Vibration Distribution (Histogram)
        fig_hist_rms = px.histogram(
            filtered_df,
            x="total_rms",
            nbins=35,
            title="<b>Total RMS Vibration Distribution</b>",
            marginal="box",
            color_discrete_sequence=["#00D4AA"]
        )
        fig_hist_rms.update_layout(**dark_layout, height=340)
        fig_hist_rms.update_xaxes(title_text="Total RMS")
        st.plotly_chart(fig_hist_rms, use_container_width=True)

    with vib_sub4:
        # E. Peak-to-Peak Analysis
        fig_p2p = go.Figure()
        fig_p2p.add_trace(go.Box(y=filtered_df["x_p2p"], name="X P2P", marker_color="#EF4444"))
        fig_p2p.add_trace(go.Box(y=filtered_df["y_p2p"], name="Y P2P", marker_color="#00D4AA"))
        fig_p2p.add_trace(go.Box(y=filtered_df["z_p2p"], name="Z P2P", marker_color="#3B82F6"))
        fig_p2p.update_layout(
            **dark_layout,
            title="<b>Peak-to-Peak Excursion Ranges (Box Plot)</b>",
            height=340
        )
        fig_p2p.update_yaxes(title_text="Raw ADC Peak-to-Peak")
        st.plotly_chart(fig_p2p, use_container_width=True)


# =========================================================
# TAB 3: RPM & MOTOR PERFORMANCE
# =========================================================
with tab3:
    st.markdown('<div class="section-title">Rotational Speed, Drive PWM & Electro-Mechanical Response</div>', unsafe_allow_html=True)
    
    col_rpm1, col_rpm2 = st.columns(2)
    with col_rpm1:
        # A. RPM Trend
        fig_rpm_trend = go.Figure()
        fig_rpm_trend.add_trace(go.Scatter(
            x=filtered_df["timestamp"],
            y=filtered_df["rpm"],
            mode="lines",
            line=dict(color="#00D4AA", width=1.5),
            hovertemplate="Time: %{x|%H:%M:%S}<br>RPM: %{y:,.1f}<extra></extra>"
        ))
        fig_rpm_trend.update_layout(
            **dark_layout,
            title="<b>Rotational Speed Trend (RPM)</b>",
            hovermode="x unified",
            height=330
        )
        fig_rpm_trend.update_yaxes(title_text="Revolutions Per Minute")
        st.plotly_chart(fig_rpm_trend, use_container_width=True)

    with col_rpm2:
        # B. RPM Distribution (with mean and median)
        mean_rpm_val = filtered_df["rpm"].mean()
        median_rpm_val = filtered_df["rpm"].median()
        fig_rpm_hist = px.histogram(
            filtered_df,
            x="rpm",
            nbins=30,
            title="<b>RPM Frequency Distribution</b>",
            color_discrete_sequence=["#3B82F6"]
        )
        fig_rpm_hist.add_vline(x=mean_rpm_val, line_dash="dash", line_color="#00D4AA", annotation_text=f"Mean: {mean_rpm_val:.0f}")
        fig_rpm_hist.add_vline(x=median_rpm_val, line_dash="dot", line_color="#F59E0B", annotation_text=f"Median: {median_rpm_val:.0f}")
        fig_rpm_hist.update_layout(**dark_layout, height=330)
        fig_rpm_hist.update_xaxes(title_text="RPM")
        st.plotly_chart(fig_rpm_hist, use_container_width=True)

    col_rpm3, col_rpm4 = st.columns(2)
    with col_rpm3:
        # C. RPM vs PWM (Scatter)
        fig_rpm_pwm_scat = px.scatter(
            filtered_df,
            x="pwm",
            y="rpm",
            color="mode",
            symbol="direction",
            title="<b>RPM vs Commanded PWM (Drive Response)</b>",
            color_discrete_sequence=["#00D4AA", "#3B82F6", "#F59E0B"],
            hover_data=["total_rms", "timestamp"]
        )
        fig_rpm_pwm_scat.update_layout(**dark_layout, height=350)
        fig_rpm_pwm_scat.update_xaxes(title_text="PWM Duty Cycle (0-255)")
        fig_rpm_pwm_scat.update_yaxes(title_text="Rotational Speed (RPM)")
        st.plotly_chart(fig_rpm_pwm_scat, use_container_width=True)

    with col_rpm4:
        # D. RPM vs Total RMS
        fig_rpm_rms = px.scatter(
            filtered_df,
            x="rpm",
            y="total_rms",
            color="pwm",
            title="<b>Vibration (Total RMS) vs Rotational Speed (RPM)</b>",
            color_continuous_scale="Viridis",
            hover_data=["mode", "direction"]
        )
        fig_rpm_rms.update_layout(**dark_layout, height=350)
        fig_rpm_rms.update_xaxes(title_text="Rotational Speed (RPM)")
        fig_rpm_rms.update_yaxes(title_text="Total Vibration RMS")
        st.plotly_chart(fig_rpm_rms, use_container_width=True)

    # E. Operating Regime Comparison (PWM Binning)
    st.markdown('<div class="section-title">Operating Regimes (PWM Binning & Performance)</div>', unsafe_allow_html=True)
    regime_bins = [0, 1, 50, 100, 150, 200, 255]
    regime_labels = ["0 (Off)", "1-50 (Low)", "51-100 (Med-Low)", "101-150 (Med)", "151-200 (Med-High)", "201-255 (Max)"]
    
    df_regime = filtered_df.copy()
    df_regime["regime"] = pd.cut(df_regime["pwm"], bins=regime_bins, labels=regime_labels, include_lowest=True)
    regime_summary = df_regime.groupby("regime", observed=False).agg(
        record_count=("pwm", "count"),
        avg_rpm=("rpm", "mean"),
        avg_rms=("total_rms", "mean"),
        max_rms=("total_rms", "max")
    ).reset_index()

    fig_regime = make_subplots(specs=[[{"secondary_y": True}]])
    fig_regime.add_trace(
        go.Bar(
            x=regime_summary["regime"],
            y=regime_summary["avg_rpm"],
            name="Average RPM",
            marker_color="#00D4AA"
        ),
        secondary_y=False
    )
    fig_regime.add_trace(
        go.Scatter(
            x=regime_summary["regime"],
            y=regime_summary["avg_rms"],
            name="Average Total RMS",
            mode="lines+markers",
            line=dict(color="#F59E0B", width=2.5)
        ),
        secondary_y=True
    )
    fig_regime.update_layout(
        **dark_layout,
        title="<b>Speed & Vibration Profile by Operating Regime (PWM Bins)</b>",
        height=340
    )
    fig_regime.update_yaxes(title_text="Average RPM", secondary_y=False)
    fig_regime.update_yaxes(title_text="Average Vibration RMS", secondary_y=True, showgrid=False)
    st.plotly_chart(fig_regime, use_container_width=True)


# =========================================================
# TAB 4: COMPARATIVE ANALYSIS
# =========================================================
with tab4:
    st.markdown('<div class="section-title">Comparative Analysis across Conditions, Directions & Modes</div>', unsafe_allow_html=True)
    
    comp_c1, comp_c2 = st.columns(2)
    with comp_c1:
        # Running vs Stopped Comparison (Box plots)
        fig_run_stop = px.box(
            filtered_df,
            x="motor_running",
            y="total_rms",
            color="motor_running",
            title="<b>Total Vibration RMS: Running vs Stopped Baseline</b>",
            color_discrete_map={True: "#00D4AA", False: "#64748B"},
            labels={"motor_running": "Motor Running", "total_rms": "Total RMS"}
        )
        fig_run_stop.update_layout(**dark_layout, height=330, showlegend=False)
        st.plotly_chart(fig_run_stop, use_container_width=True)

    with comp_c2:
        # Forward vs Reverse Comparison (Violin / Box plot)
        fig_dir_comp = px.box(
            filtered_df,
            x="direction",
            y="total_rms",
            color="direction",
            title="<b>Vibration Distribution: Forward (FWD) vs Reverse (REV)</b>",
            color_discrete_map={"FWD": "#3B82F6", "REV": "#F59E0B"}
        )
        fig_dir_comp.update_layout(**dark_layout, height=330, showlegend=False)
        st.plotly_chart(fig_dir_comp, use_container_width=True)

    comp_c3, comp_c4 = st.columns(2)
    with comp_c3:
        # Operating Modes: RPM Comparison
        fig_mode_rpm = px.box(
            filtered_df[filtered_df["motor_running"] == True],
            x="mode",
            y="rpm",
            color="mode",
            title="<b>RPM Distributions Across Operating Modes (Running Only)</b>",
            color_discrete_sequence=["#00D4AA", "#3B82F6", "#F59E0B"]
        )
        fig_mode_rpm.update_layout(**dark_layout, height=330, showlegend=False)
        st.plotly_chart(fig_mode_rpm, use_container_width=True)

    with comp_c4:
        # Operating Modes: Vibration Comparison
        fig_mode_vib = px.box(
            filtered_df,
            x="mode",
            y="total_rms",
            color="mode",
            title="<b>Vibration Distributions Across Modes (MANUAL, RAMP, SWEEP)</b>",
            color_discrete_sequence=["#00D4AA", "#3B82F6", "#F59E0B"]
        )
        fig_mode_vib.update_layout(**dark_layout, height=330, showlegend=False)
        st.plotly_chart(fig_mode_vib, use_container_width=True)


# =========================================================
# TAB 5: CORRELATION & INSIGHTS
# =========================================================
with tab5:
    st.markdown('<div class="section-title">Statistical Correlation & Data-Driven Technical Insights</div>', unsafe_allow_html=True)
    
    numeric_corr_cols = [
        "rpm", "pwm", "x_rms", "y_rms", "z_rms", "total_rms",
        "x_p2p", "y_p2p", "z_p2p", "x_mean", "y_mean", "z_mean"
    ]
    available_corr_cols = [c for c in numeric_corr_cols if c in filtered_df.columns]
    
    corr_matrix = filtered_df[available_corr_cols].corr()

    col_heatmap, col_insights = st.columns([1.2, 1])
    with col_heatmap:
        # Correlation Heatmap
        fig_heat = px.imshow(
            corr_matrix,
            text_auto=".2f",
            aspect="auto",
            color_continuous_scale="RdBu_r",
            zmin=-1.0,
            zmax=1.0,
            title="<b>Pearson Correlation Heatmap (Selected Dataset)</b>"
        )
        fig_heat.update_layout(**dark_layout, height=480)
        st.plotly_chart(fig_heat, use_container_width=True)

    with col_insights:
        st.markdown('<div class="section-title">Automated Telemetry Insights</div>', unsafe_allow_html=True)
        
        # 1. Dominant vibration axis
        axis_means_dict = {
            "X-Axis": filtered_df["x_rms"].mean(),
            "Y-Axis": filtered_df["y_rms"].mean(),
            "Z-Axis": filtered_df["z_rms"].mean()
        }
        max_axis = max(axis_means_dict, key=axis_means_dict.get)
        
        # 2. Strongest linear relationship
        corr_unstacked = corr_matrix.abs().unstack()
        corr_unstacked = corr_unstacked[corr_unstacked < 0.999]  # Exclude self-correlation
        if not corr_unstacked.empty:
            strongest_pair = corr_unstacked.idxmax()
            strongest_val = corr_matrix.loc[strongest_pair[0], strongest_pair[1]]
        else:
            strongest_pair = ("N/A", "N/A")
            strongest_val = 0.0

        # 3. Running vs stopped vibration differential
        run_mean_rms = filtered_df[filtered_df["motor_running"]]["total_rms"].mean() if filtered_df["motor_running"].any() else 0
        stop_mean_rms = filtered_df[~filtered_df["motor_running"]]["total_rms"].mean() if (~filtered_df["motor_running"]).any() else 0
        diff_pct = (((run_mean_rms - stop_mean_rms) / stop_mean_rms) * 100) if stop_mean_rms > 0 else 0

        # 4. Mode with highest vibration
        mode_vib_mean = filtered_df.groupby("mode")["total_rms"].mean()
        highest_vib_mode = mode_vib_mean.idxmax() if not mode_vib_mean.empty else "N/A"
        highest_vib_val = mode_vib_mean.max() if not mode_vib_mean.empty else 0

        # 5. Outlier/Spike count (beyond 3-sigma)
        sigma3 = filtered_df["total_rms"].mean() + 3 * filtered_df["total_rms"].std()
        spike_count = (filtered_df["total_rms"] > sigma3).sum()

        st.markdown(f"""
        <div class="scada-alert-box" style="border-left-color: #00D4AA; background: #161D26; color: #F1F5F9;">
            <strong style="color: #00D4AA;">1. Dominant Vibration Energy:</strong><br>
            The <strong>{max_axis}</strong> exhibits the highest mean vibration at <strong>{axis_means_dict[max_axis]:.2f} RMS</strong> 
            (compared to X: {axis_means_dict['X-Axis']:.1f}, Y: {axis_means_dict['Y-Axis']:.1f}, Z: {axis_means_dict['Z-Axis']:.1f}).
        </div>
        
        <div class="scada-alert-box" style="border-left-color: #3B82F6; background: #161D26; color: #F1F5F9;">
            <strong style="color: #3B82F6;">2. Strongest Correlated Pair:</strong><br>
            Highest linear dependency detected between <strong>{strongest_pair[0]}</strong> and <strong>{strongest_pair[1]}</strong> 
            with a Pearson r = <strong>{strongest_val:.2f}</strong>.
        </div>
        
        <div class="scada-alert-box" style="border-left-color: #F59E0B; background: #161D26; color: #F1F5F9;">
            <strong style="color: #F59E0B;">3. State Vibration Variance:</strong><br>
            Active motor running induces a <strong>+{diff_pct:.1f}% increase</strong> in vibration magnitude over baseline stopped state 
            ({run_mean_rms:.2f} RMS active vs {stop_mean_rms:.2f} RMS ambient).
        </div>
        
        <div class="scada-alert-box" style="border-left-color: #EF4444; background: #161D26; color: #F1F5F9;">
            <strong style="color: #EF4444;">4. Mode Impact & Anomalies:</strong><br>
            The <strong>{highest_vib_mode}</strong> mode generates the highest average vibration (<strong>{highest_vib_val:.2f} RMS</strong>). 
            Identified <strong>{spike_count} samples</strong> exceeding the statistical 3-sigma limit (> {sigma3:.1f} RMS).
        </div>
        """, unsafe_allow_html=True)
        st.caption("ℹ️ *Note: Insights are computed directly from the active filtered records. Correlation does not imply physical causation.*")


# =========================================================
# TAB 6: DATA EXPLORER
# =========================================================
with tab6:
    st.markdown('<div class="section-title">Telemetry Record Explorer & Multi-Format Exporter</div>', unsafe_allow_html=True)
    
    col_exp1, col_exp2 = st.columns([2, 1])
    with col_exp1:
        search_query = st.text_input("🔍 Search Telemetry by Mode, Direction, or Timestamp", placeholder="e.g. MANUAL, FWD, 16:45...")
    with col_exp2:
        export_columns = st.multiselect(
            "Select Columns to Display & Export",
            options=filtered_df.columns.tolist(),
            default=["timestamp", "mode", "direction", "pwm", "rpm", "total_rms", "x_rms", "y_rms", "z_rms", "motor_running"]
        )

    # Apply search filter
    display_df = filtered_df.copy()
    if search_query:
        mask = (
            display_df["mode"].astype(str).str.contains(search_query, case=False) |
            display_df["direction"].astype(str).str.contains(search_query, case=False) |
            display_df["timestamp"].astype(str).str.contains(search_query, case=False)
        )
        display_df = display_df[mask]

    selected_display_df = display_df[export_columns] if export_columns else display_df
    st.dataframe(selected_display_df, use_container_width=True, height=420)

    # Export Suite
    st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
    exp_btn1, exp_btn2 = st.columns(2)
    
    with exp_btn1:
        csv_data = selected_display_df.to_csv(index=False).encode("utf-8")
        st.download_button(
            label="📥 Download Filtered Dataset (CSV)",
            data=csv_data,
            file_name=f"filtered_telemetry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            mime="text/csv",
            use_container_width=True
        )

    with exp_btn2:
        # Buffer Excel export using io.BytesIO
        excel_buffer = io.BytesIO()
        try:
            with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                selected_display_df.to_excel(writer, index=False, sheet_name="Telemetry")
            st.download_button(
                label="📊 Download Filtered Dataset (Excel)",
                data=excel_buffer.getvalue(),
                file_name=f"filtered_telemetry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True
            )
        except Exception:
            # Fallback if openpyxl isn't available
            st.download_button(
                label="📥 Download Filtered Data (CSV Alternative)",
                data=csv_data,
                file_name=f"filtered_telemetry_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
                mime="text/csv",
                use_container_width=True
            )
