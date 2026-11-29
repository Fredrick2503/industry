"""
Industrial IoT / SCADA UI Styling and Reusable Components
Phase 1 UI Modernization
"""

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=JetBrains+Mono:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, sans-serif;
    color: #F1F5F9;
}

code, kbd, samp, pre {
    font-family: 'JetBrains Mono', monospace;
}

/* Backgrounds & Main Canvas */
.stApp {
    background-color: #0B0F14 !important;
}

.main .block-container {
    padding-top: 1.25rem !important;
    padding-bottom: 2rem !important;
    max-width: 100% !important;
    padding-left: 2rem !important;
    padding-right: 2rem !important;
}

/* Top Header Bar */
.scada-header {
    background: #11161D;
    border: 1px solid #273240;
    border-radius: 8px;
    padding: 14px 20px;
    margin-bottom: 1.25rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
}

.scada-title-wrap {
    display: flex;
    align-items: center;
    gap: 12px;
}

.scada-badge-icon {
    background: rgba(0, 212, 170, 0.12);
    border: 1px solid rgba(0, 212, 170, 0.35);
    color: #00D4AA;
    padding: 6px 10px;
    border-radius: 6px;
    font-size: 1.25rem;
    display: flex;
    align-items: center;
    justify-content: center;
}

.scada-title {
    font-size: 1.2rem;
    font-weight: 700;
    letter-spacing: 0.05em;
    color: #F1F5F9;
    margin: 0;
    text-transform: uppercase;
}

.scada-subtitle {
    font-size: 0.78rem;
    color: #94A3B8;
    margin: 2px 0 0 0;
    font-family: 'JetBrains Mono', monospace;
    letter-spacing: 0.02em;
}

.scada-status-strip {
    display: flex;
    align-items: center;
    gap: 16px;
    flex-wrap: wrap;
}

.scada-pill {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    padding: 4px 10px;
    border-radius: 4px;
    font-size: 0.75rem;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 500;
    background: #161D26;
    border: 1px solid #273240;
    color: #94A3B8;
}

.scada-dot {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    display: inline-block;
}

.dot-online {
    background-color: #00D4AA;
    box-shadow: 0 0 8px rgba(0, 212, 170, 0.6);
}

.dot-offline {
    background-color: #EF4444;
    box-shadow: 0 0 8px rgba(239, 68, 68, 0.6);
}

.dot-warn {
    background-color: #F59E0B;
}

/* KPI Card Styling */
.kpi-container {
    background: #161D26;
    border: 1px solid #273240;
    border-radius: 8px;
    padding: 14px 16px;
    margin-bottom: 0.75rem;
    position: relative;
    overflow: hidden;
    min-height: 112px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
}

.kpi-container:hover {
    border-color: #3B82F6;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
}

.kpi-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
}

.kpi-label {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #94A3B8;
}

.kpi-badge {
    font-size: 0.7rem;
    padding: 2px 6px;
    border-radius: 4px;
    font-family: 'JetBrains Mono', monospace;
    font-weight: 600;
}

.badge-teal {
    background: rgba(0, 212, 170, 0.15);
    color: #00D4AA;
    border: 1px solid rgba(0, 212, 170, 0.3);
}

.badge-blue {
    background: rgba(59, 130, 246, 0.15);
    color: #3B82F6;
    border: 1px solid rgba(59, 130, 246, 0.3);
}

.badge-amber {
    background: rgba(245, 158, 11, 0.15);
    color: #F59E0B;
    border: 1px solid rgba(245, 158, 11, 0.3);
}

.badge-red {
    background: rgba(239, 68, 68, 0.15);
    color: #EF4444;
    border: 1px solid rgba(239, 68, 68, 0.3);
}

.kpi-val {
    font-size: 1.85rem;
    font-weight: 700;
    color: #F1F5F9;
    font-family: 'JetBrains Mono', monospace;
    line-height: 1.1;
    margin-bottom: 4px;
}

.kpi-unit {
    font-size: 0.9rem;
    font-weight: 400;
    color: #94A3B8;
    margin-left: 4px;
}

.kpi-sub {
    font-size: 0.72rem;
    color: #64748B;
    display: flex;
    align-items: center;
    gap: 4px;
}

/* Sidebar Styling */
section[data-testid="stSidebar"] {
    background-color: #11161D !important;
    border-right: 1px solid #273240 !important;
}

section[data-testid="stSidebar"] .block-container {
    padding-top: 1.5rem !important;
    padding-left: 1.25rem !important;
    padding-right: 1.25rem !important;
}

.sidebar-section-title {
    font-size: 0.72rem;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.08em;
    color: #64748B;
    margin-top: 1.25rem;
    margin-bottom: 0.75rem;
    display: flex;
    align-items: center;
    gap: 6px;
    border-bottom: 1px solid #1C2530;
    padding-bottom: 4px;
}

.sidebar-info-row {
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 0.78rem;
    padding: 4px 0;
    font-family: 'JetBrains Mono', monospace;
}

.sidebar-info-label {
    color: #64748B;
}

.sidebar-info-value {
    color: #F1F5F9;
    font-weight: 500;
}

/* Card & Section Containers */
.section-card {
    background: #11161D;
    border: 1px solid #273240;
    border-radius: 8px;
    padding: 16px;
    margin-bottom: 1.25rem;
}

.section-title {
    font-size: 0.88rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: #F1F5F9;
    margin-bottom: 12px;
    display: flex;
    align-items: center;
    gap: 8px;
    border-left: 3px solid #00D4AA;
    padding-left: 8px;
}

/* Tabs Styling */
.stTabs [data-baseweb="tab-list"] {
    gap: 4px;
    background-color: #11161D;
    border: 1px solid #273240;
    border-radius: 8px;
    padding: 4px;
    margin-bottom: 1rem;
}

.stTabs [data-baseweb="tab"] {
    border-radius: 6px;
    color: #94A3B8 !important;
    font-size: 0.82rem;
    font-weight: 600;
    padding: 8px 16px !important;
    border: none !important;
    background: transparent;
    transition: all 0.2s ease;
}

.stTabs [data-baseweb="tab"]:hover {
    color: #F1F5F9 !important;
    background: rgba(255, 255, 255, 0.03);
}

.stTabs [aria-selected="true"] {
    background-color: #161D26 !important;
    color: #00D4AA !important;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.2);
    border: 1px solid #273240 !important;
}

/* Native buttons and inputs dark polishing */
.stButton > button {
    border-radius: 6px;
    font-weight: 600;
    letter-spacing: 0.02em;
    border: 1px solid #273240;
    transition: all 0.2s ease;
}

.stButton > button:hover {
    border-color: #00D4AA;
}

/* Primary button (START) */
.stButton > button[kind="primary"] {
    background-color: #00D4AA !important;
    color: #0B0F14 !important;
    border: none !important;
}
.stButton > button[kind="primary"]:hover {
    background-color: #00BF99 !important;
}

/* Secondary button (STOP) */
.stButton > button[kind="secondary"] {
    background-color: #1C2530 !important;
    color: #EF4444 !important;
    border-color: #EF4444 !important;
}
.stButton > button[kind="secondary"]:hover {
    background-color: rgba(239, 68, 68, 0.15) !important;
}

/* Alert Banner Styling */
.scada-alert-box {
    background: rgba(239, 68, 68, 0.1);
    border: 1px solid rgba(239, 68, 68, 0.3);
    border-left: 4px solid #EF4444;
    border-radius: 6px;
    padding: 10px 14px;
    margin-bottom: 1rem;
    font-size: 0.82rem;
    font-family: 'JetBrains Mono', monospace;
    color: #FCA5A5;
}
</style>
"""


def render_header(title="MOTOR MONITORING SYSTEM",
                  subtitle="Industrial IoT · Predictive Maintenance",
                  mqtt_connected=False,
                  broker_info="10.67.253.201:1883",
                  mode="--",
                  motor_running=False,
                  last_timestamp="--"):
    """Renders the top SCADA industrial monitoring header."""
    online_class = "dot-online" if mqtt_connected else "dot-offline"
    conn_text = "CONNECTED" if mqtt_connected else "OFFLINE"
    
    state_badge_class = "badge-teal" if motor_running else "badge-red"
    state_text = "RUNNING" if motor_running else "STOPPED"
    
    html = f"""
    <div class="scada-header">
        <div class="scada-title-wrap">
            <div class="scada-badge-icon">⚙️</div>
            <div>
                <div class="scada-title">{title}</div>
                <div class="scada-subtitle">{subtitle}</div>
            </div>
        </div>
        <div class="scada-status-strip">
            <div class="scada-pill">
                <span class="scada-dot {online_class}"></span>
                <span>MQTT: {conn_text} ({broker_info})</span>
            </div>
            <div class="scada-pill">
                <span>STATE:</span>
                <span class="kpi-badge {state_badge_class}">{state_text}</span>
            </div>
            <div class="scada-pill">
                <span>MODE:</span>
                <span style="color: #F1F5F9;">{mode}</span>
            </div>
            <div class="scada-pill">
                <span>UPDATED:</span>
                <span style="color: #64748B;">{last_timestamp}</span>
            </div>
        </div>
    </div>
    """
    return html


def render_kpi_card(label, value, unit="", subtext="", badge="", badge_type="teal"):
    """Renders a single modern SCADA KPI card."""
    badge_html = f'<span class="kpi-badge badge-{badge_type}">{badge}</span>' if badge else ''
    unit_html = f'<span class="kpi-unit">{unit}</span>' if unit else ''
    
    html = f"""
    <div class="kpi-container">
        <div class="kpi-top">
            <span class="kpi-label">{label}</span>
            {badge_html}
        </div>
        <div class="kpi-val">{value}{unit_html}</div>
        <div class="kpi-sub">{subtext}</div>
    </div>
    """
    return html


def render_sidebar_section(title, icon=""):
    """Renders a styled section divider in the sidebar."""
    icon_str = f"{icon} " if icon else ""
    return f'<div class="sidebar-section-title">{icon_str}{title}</div>'


def render_sidebar_row(label, value):
    """Renders a key-value telemetry/info row in the sidebar."""
    return f"""
    <div class="sidebar-info-row">
        <span class="sidebar-info-label">{label}</span>
        <span class="sidebar-info-value">{value}</span>
    </div>
    """


def render_historical_header(title="MOTOR ANALYTICS",
                             subtitle="Historical Performance & Vibration Analysis",
                             filename="",
                             records_count=0,
                             start_time="",
                             end_time="",
                             duration_str="",
                             sample_rate_str=""):
    """Renders the top SCADA industrial monitoring header for Historical Analytics without MQTT dependence."""
    html = f"""
    <div class="scada-header">
        <div class="scada-title-wrap">
            <div class="scada-badge-icon">📊</div>
            <div>
                <div class="scada-title">{title}</div>
                <div class="scada-subtitle">{subtitle}</div>
            </div>
        </div>
        <div class="scada-status-strip">
            <div class="scada-pill">
                <span class="scada-dot dot-online"></span>
                <span>FILE: <strong style="color: #00D4AA;">{filename}</strong></span>
            </div>
            <div class="scada-pill">
                <span>RECORDS:</span>
                <span class="kpi-badge badge-teal">{records_count:,}</span>
            </div>
            <div class="scada-pill">
                <span>WINDOW:</span>
                <span style="color: #F1F5F9;">{start_time} → {end_time}</span>
            </div>
            <div class="scada-pill">
                <span>DURATION:</span>
                <span style="color: #3B82F6;">{duration_str}</span>
            </div>
            <div class="scada-pill">
                <span>SAMPLING:</span>
                <span style="color: #94A3B8;">{sample_rate_str}</span>
            </div>
        </div>
    </div>
    """
    return html


def get_plotly_dark_layout():
    """Returns a standardized Plotly dictionary layout matching the SCADA dark theme."""
    return dict(
        paper_bgcolor="#11161D",
        plot_bgcolor="#161D26",
        font=dict(family="Plus Jakarta Sans, sans-serif", color="#94A3B8", size=11),
        title_font=dict(family="Plus Jakarta Sans, sans-serif", color="#F1F5F9", size=13),
        hoverlabel=dict(
            bgcolor="#1C2530",
            bordercolor="#273240",
            font=dict(family="JetBrains Mono, monospace", color="#F1F5F9", size=11)
        ),
        xaxis=dict(
            gridcolor="#273240",
            zerolinecolor="#273240",
            tickfont=dict(color="#64748B", size=10),
            title_font=dict(color="#94A3B8", size=11)
        ),
        yaxis=dict(
            gridcolor="#273240",
            zerolinecolor="#273240",
            tickfont=dict(color="#64748B", size=10),
            title_font=dict(color="#94A3B8", size=11)
        ),
        legend=dict(
            bgcolor="rgba(22, 29, 38, 0.7)",
            bordercolor="#273240",
            font=dict(color="#F1F5F9", size=10),
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1
        ),
        margin=dict(l=45, r=25, t=45, b=35)
    )

