import streamlit as st
import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from pathlib import Path
from datetime import datetime, timedelta

st.set_page_config(page_title="Motor Analytics Dashboard", page_icon="📊", layout="wide")

DATA_DIR = Path("data")

@st.cache_data
def load_all_csv_data():
    csv_files = sorted(DATA_DIR.glob("motor_data_*.csv"))
    if not csv_files:
        return pd.DataFrame()
    dfs = []
    for f in csv_files:
        try:
            df = pd.read_csv(f)
            dfs.append(df)
        except Exception as e:
            st.warning(f"Could not load {f.name}: {e}")
    if not dfs:
        return pd.DataFrame()
    return pd.concat(dfs, ignore_index=True)

def prepare_data(df):
    df = df.copy()
    df['timestamp'] = pd.to_datetime(df['timestamp'])
    df['date'] = df['timestamp'].dt.date
    df['hour'] = df['timestamp'].dt.hour
    df['minute'] = df['timestamp'].dt.minute
    df['running'] = df['motor_running'].astype(bool)
    return df

df = load_all_csv_data()
if df.empty:
    st.error("No CSV data found in data/ directory")
    st.stop()

df = prepare_data(df)

st.title("📊 Motor Analytics Dashboard")
st.caption(f"Analyzing {len(df)} records from {df['timestamp'].min()} to {df['timestamp'].max()}")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📈 Time Series", "🥧 Distribution", "📊 Comparisons", "🔄 Correlations", "⚡ Performance", "📋 Summary"
])

with tab1:
    st.header("Time Series Analysis")
    
    col1, col2 = st.columns([3, 1])
    with col2:
        metric = st.selectbox("Select Metric", 
            ["total_rms", "x_rms", "y_rms", "z_rms", "rpm", "pwm", "x_p2p", "y_p2p", "z_p2p"])
        show_running_only = st.checkbox("Show running only", value=True)
        window = st.slider("Moving Average Window", 1, 50, 10)
    
    plot_df = df[df['running']] if show_running_only else df
    
    fig = make_subplots(rows=2, cols=1, shared_xaxes=True, 
                        vertical_spacing=0.1, row_heights=[0.7, 0.3],
                        subplot_titles=[f"{metric} Over Time", "PWM & RPM"])
    
    fig.add_trace(go.Scatter(x=plot_df['timestamp'], y=plot_df[metric],
                            mode='lines', name=metric, line=dict(color='blue', width=1)),
                  row=1, col=1)
    
    if window > 1:
        ma = plot_df[metric].rolling(window=window, center=True).mean()
        fig.add_trace(go.Scatter(x=plot_df['timestamp'], y=ma,
                                mode='lines', name=f'MA({window})', 
                                line=dict(color='red', width=2, dash='dash')),
                      row=1, col=1)
    
    fig.add_trace(go.Scatter(x=plot_df['timestamp'], y=plot_df['rpm'],
                            mode='lines', name='RPM', line=dict(color='green')),
                  row=2, col=1)
    fig.add_trace(go.Scatter(x=plot_df['timestamp'], y=plot_df['pwm'],
                            mode='lines', name='PWM', line=dict(color='orange'),
                            yaxis='y2'),
                  row=2, col=1)
    
    fig.update_layout(height=600, hovermode='x unified',
                      yaxis2=dict(overlaying='y', side='right', title='PWM'))
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Vibration Axes Comparison")
    vib_fig = go.Figure()
    for axis, color in [('x_rms', 'red'), ('y_rms', 'green'), ('z_rms', 'blue'), ('total_rms', 'black')]:
        vib_fig.add_trace(go.Scatter(x=plot_df['timestamp'], y=plot_df[axis],
                                    mode='lines', name=axis, line=dict(color=color, width=1)))
    vib_fig.update_layout(height=400, hovermode='x unified')
    st.plotly_chart(vib_fig, use_container_width=True)

with tab2:
    st.header("Distribution Analysis")
    
    col1, col2 = st.columns(2)
    
    with col1:
        st.subheader("Operating Mode Distribution")
        mode_counts = df['mode'].value_counts()
        fig_pie = px.pie(values=mode_counts.values, names=mode_counts.index,
                         title="Operating Modes", hole=0.4)
        st.plotly_chart(fig_pie, use_container_width=True)
        
        st.subheader("Motor Running Status")
        run_counts = df['motor_running'].value_counts().map({True: 'Running', False: 'Stopped'})
        fig_pie2 = px.pie(values=run_counts.values, names=run_counts.index,
                          title="Motor State", hole=0.4,
                          color_discrete_map={'Running': 'green', 'Stopped': 'red'})
        st.plotly_chart(fig_pie2, use_container_width=True)
    
    with col2:
        st.subheader("Direction Distribution")
        dir_counts = df['direction'].value_counts()
        fig_pie3 = px.pie(values=dir_counts.values, names=dir_counts.index,
                          title="Motor Direction", hole=0.4)
        st.plotly_chart(fig_pie3, use_container_width=True)
        
        st.subheader("PWM Range Distribution")
        pwm_bins = pd.cut(df['pwm'], bins=[0, 1, 50, 100, 150, 200, 255], 
                          labels=['0 (Off)', '1-50', '51-100', '101-150', '151-200', '201-255'])
        pwm_dist = pwm_bins.value_counts().sort_index()
        fig_bar = px.bar(x=pwm_dist.index.astype(str), y=pwm_dist.values,
                         title="PWM Range Distribution", labels={'x': 'PWM Range', 'y': 'Count'})
        st.plotly_chart(fig_bar, use_container_width=True)
    
    st.subheader("Vibration Distribution (Histogram)")
    metric_hist = st.selectbox("Select Vibration Metric", 
                               ["total_rms", "x_rms", "y_rms", "z_rms", "x_p2p", "y_p2p", "z_p2p"])
    fig_hist = px.histogram(df[df['running']], x=metric_hist, nbins=50,
                            title=f"{metric_hist} Distribution (Running Only)",
                            marginal="box")
    st.plotly_chart(fig_hist, use_container_width=True)
    
    st.subheader("RPM Distribution by PWM Level")
    df_running = df[df['running']].copy()
    df_running['pwm_bin'] = pd.cut(df_running['pwm'], bins=10)
    fig_box = px.box(df_running, x='pwm_bin', y='rpm',
                     title="RPM Distribution Across PWM Levels")
    fig_box.update_xaxes(tickangle=45)
    st.plotly_chart(fig_box, use_container_width=True)

with tab3:
    st.header("Comparative Analysis")
    
    st.subheader("Daily Aggregates")
    daily = df[df['running']].groupby('date').agg({
        'total_rms': ['mean', 'max', 'std'],
        'rpm': ['mean', 'max'],
        'pwm': 'mean',
        'x_rms': 'mean',
        'y_rms': 'mean',
        'z_rms': 'mean',
    }).round(2)
    daily.columns = ['_'.join(col).strip() for col in daily.columns.values]
    daily = daily.reset_index()
    
    col1, col2 = st.columns(2)
    with col1:
        fig = px.bar(daily, x='date', y='total_rms_mean', 
                     error_y='total_rms_std',
                     title="Daily Average Total Vibration RMS")
        st.plotly_chart(fig, use_container_width=True)
    with col2:
        fig = px.line(daily, x='date', y=['x_rms_mean', 'y_rms_mean', 'z_rms_mean'],
                      title="Daily Average Vibration by Axis")
        st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Hourly Patterns")
    hourly = df[df['running']].groupby('hour').agg({
        'total_rms': 'mean',
        'rpm': 'mean',
        'pwm': 'mean',
    }).reset_index()
    
    fig = make_subplots(specs=[[{"secondary_y": True}]])
    fig.add_trace(go.Bar(x=hourly['hour'], y=hourly['total_rms'], 
                         name='Avg Vibration', marker_color='lightblue'), secondary_y=False)
    fig.add_trace(go.Scatter(x=hourly['hour'], y=hourly['rpm'],
                            name='Avg RPM', mode='lines+markers', line=dict(color='red')), secondary_y=True)
    fig.update_xaxes(title_text="Hour of Day")
    fig.update_yaxes(title_text="Vibration RMS", secondary_y=False)
    fig.update_yaxes(title_text="RPM", secondary_y=True)
    fig.update_layout(title="Hourly Vibration & RPM Patterns")
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("PWM vs Performance Scatter")
    fig = px.scatter(df[df['running']], x='pwm', y='rpm', color='total_rms',
                     size='total_rms', hover_data=['x_rms', 'y_rms', 'z_rms'],
                     title="RPM vs PWM colored by Vibration",
                     color_continuous_scale='Viridis')
    st.plotly_chart(fig, use_container_width=True)

with tab4:
    st.header("Correlation Analysis")
    
    numeric_cols = ['total_rms', 'x_rms', 'y_rms', 'z_rms', 'x_p2p', 'y_p2p', 'z_p2p',
                    'x_mean', 'y_mean', 'z_mean', 'rpm', 'pwm']
    
    corr_df = df[df['running']][numeric_cols].corr()
    
    fig = px.imshow(corr_df, text_auto='.2f', aspect='auto',
                    color_continuous_scale='RdBu', zmin=-1, zmax=1,
                    title="Correlation Matrix (Running Only)")
    fig.update_layout(height=600)
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Key Relationships")
    col1, col2 = st.columns(2)
    
    with col1:
        fig = px.scatter(df[df['running']], x='total_rms', y='rpm',
                         trendline='ols', trendline_color_override='red',
                         title="Total Vibration vs RPM")
        st.plotly_chart(fig, use_container_width=True)
    
    with col2:
        fig = px.scatter(df[df['running']], x='pwm', y='total_rms',
                         trendline='ols', trendline_color_override='red',
                         title="PWM vs Total Vibration")
        st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Axis Correlations")
    axis_corr = df[df['running']][['x_rms', 'y_rms', 'z_rms']].corr()
    fig = px.imshow(axis_corr, text_auto='.2f', color_continuous_scale='RdBu', zmin=-1, zmax=1,
                    title="Vibration Axis Cross-Correlation")
    st.plotly_chart(fig, use_container_width=True)

with tab5:
    st.header("Performance Metrics")
    
    running_df = df[df['running']]
    
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Avg RPM", f"{running_df['rpm'].mean():.0f}")
    col2.metric("Max RPM", f"{running_df['rpm'].max():.0f}")
    col3.metric("Avg Vibration", f"{running_df['total_rms'].mean():.1f}")
    col4.metric("Peak Vibration", f"{running_df['total_rms'].max():.1f}")
    
    st.subheader("Efficiency: RPM per PWM Unit")
    running_df = running_df.copy()
    running_df['rpm_per_pwm'] = running_df['rpm'] / (running_df['pwm'] + 1)
    fig = px.scatter(running_df, x='pwm', y='rpm_per_pwm', color='total_rms',
                     title="Motor Efficiency (RPM/PWM) vs PWM")
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Vibration Stability Over Time")
    running_df['vib_rolling_std'] = running_df['total_rms'].rolling(20, center=True).std()
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=running_df['timestamp'], y=running_df['total_rms'],
                            mode='lines', name='Total RMS', line=dict(color='blue', width=1)))
    fig.add_trace(go.Scatter(x=running_df['timestamp'], y=running_df['vib_rolling_std'],
                            mode='lines', name='Rolling Std (20)', line=dict(color='red', width=1),
                            yaxis='y2'))
    fig.update_layout(yaxis2=dict(overlaying='y', side='right', title='Std Dev'),
                      title="Vibration with Rolling Standard Deviation")
    st.plotly_chart(fig, use_container_width=True)
    
    st.subheader("Operating Regimes")
    regime_df = running_df.copy()
    regime_df['regime'] = pd.cut(regime_df['pwm'], bins=[0, 50, 100, 150, 200, 255],
                                  labels=['Idle', 'Low', 'Medium', 'High', 'Max'])
    regime_stats = regime_df.groupby('regime').agg({
        'rpm': ['mean', 'std'],
        'total_rms': ['mean', 'std'],
        'pwm': 'mean'
    }).round(2)
    regime_stats.columns = ['_'.join(c).strip() for c in regime_stats.columns]
    st.dataframe(regime_stats, use_container_width=True)

with tab6:
    st.header("Data Summary")
    
    st.subheader("Overall Statistics")
    stats = df.describe().round(2)
    st.dataframe(stats, use_container_width=True)
    
    st.subheader("Running vs Stopped Comparison")
    comp = df.groupby('motor_running').agg({
        'total_rms': ['mean', 'std', 'min', 'max'],
        'rpm': ['mean', 'std', 'min', 'max'],
        'pwm': ['mean', 'std', 'min', 'max'],
        'x_rms': 'mean',
        'y_rms': 'mean',
        'z_rms': 'mean',
    }).round(2)
    comp.columns = ['_'.join(c).strip() for c in comp.columns]
    st.dataframe(comp, use_container_width=True)
    
    st.subheader("Mode-wise Statistics")
    mode_stats = df.groupby('mode').agg({
        'total_rms': ['mean', 'max'],
        'rpm': ['mean', 'max'],
        'pwm': ['mean', 'max'],
        'motor_running': 'sum'
    }).round(2)
    mode_stats.columns = ['_'.join(c).strip() for c in mode_stats.columns]
    st.dataframe(mode_stats, use_container_width=True)
    
    st.subheader("Session Timeline")
    timeline = df.groupby('date').agg(
        records=('timestamp', 'count'),
        start_time=('timestamp', 'min'),
        end_time=('timestamp', 'max'),
        running_pct=('motor_running', 'mean'),
        avg_rpm=('rpm', 'mean'),
        avg_vib=('total_rms', 'mean'),
        max_vib=('total_rms', 'max')
    ).round(2)
    timeline['running_pct'] = (timeline['running_pct'] * 100).round(1)
    st.dataframe(timeline, use_container_width=True)
    
    csv = df.to_csv(index=False)
    st.download_button("📥 Download Full Dataset as CSV", csv,
                       f"motor_analytics_{datetime.now().strftime('%Y%m%d')}.csv",
                       "text/csv", use_container_width=True)

st.divider()
st.caption(f"Data loaded: {len(df)} records | Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")