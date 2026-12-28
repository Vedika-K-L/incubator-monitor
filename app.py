import os
from datetime import datetime, timedelta

import pandas as pd
import plotly.graph_objects as go
import requests
import streamlit as st

st.set_page_config(
    page_title="IncuGuard | Monitoring Dashboard",
    page_icon="🌡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ------------------------- Styling -------------------------
st.markdown("""
<style>
    .block-container {padding-top: 1.6rem; padding-bottom: 2rem;}
    .main-title {font-size: 2.15rem; font-weight: 800; letter-spacing: -1px;}
    .sub-title {color: #8b95a5; margin-top: -8px; margin-bottom: 22px;}
    div[data-testid="stMetric"] {
        background: rgba(120, 130, 150, 0.08);
        border: 1px solid rgba(140, 150, 170, 0.18);
        padding: 17px 18px;
        border-radius: 16px;
    }
    .status-pill {
        padding: 7px 12px; border-radius: 999px; font-weight: 700;
        display: inline-block; font-size: 0.86rem;
    }
    .safe-note {
        border-left: 4px solid #e0a12e; padding: 10px 14px;
        background: rgba(224,161,46,0.08); border-radius: 8px;
        color: inherit; font-size: 0.9rem;
    }
</style>
""", unsafe_allow_html=True)

# ------------------------- Data sources -------------------------
def get_blynk_value(token: str, pin: str):
    """Read one Blynk datastream using the Blynk Cloud External API."""
    url = "https://blynk.cloud/external/api/get"
    response = requests.get(
        url, params={"token": token, pin: ""}, timeout=8
    )
    response.raise_for_status()
    payload = response.json()
    if isinstance(payload, list):
        payload = payload[0] if payload else None
    return payload

def read_blynk(token: str):
    values = {}
    for pin in ["V0", "V1", "V2", "V3", "V4"]:
        values[pin] = get_blynk_value(token, pin)
    return {
        "s1_temp": float(values["V0"]),
        "s1_hum": float(values["V1"]),
        "s2_temp": float(values["V2"]),
        "s2_hum": float(values["V3"]),
        "status": str(values["V4"]),
    }

def demo_data():
    # Clearly simulated values for UI demonstration only.
    return {
        "s1_temp": 32.4,
        "s1_hum": 61.0,
        "s2_temp": 32.1,
        "s2_hum": 60.4,
        "status": "DEMO MODE — simulated readings",
    }

def status_label(raw):
    value = str(raw).strip().lower()
    if "error" in value or "fail" in value:
        return "Sensor error", "🔴"
    if "high" in value:
        return "High", "🟠"
    if "low" in value:
        return "Low", "🟠"
    if "normal" in value or "ok" in value:
        return "Normal", "🟢"
    if "demo" in value:
        return "Demo mode", "🟡"
    return "Status from device", "⚪"

# ------------------------- Sidebar -------------------------
st.sidebar.markdown("## 🌡️ IncuGuard")
st.sidebar.caption("Smart incubator environment monitor")
mode = st.sidebar.radio("Data source", ["Demo mode", "Blynk Cloud", "Upload CSV"])
st.sidebar.divider()

data = None
history = None
source_label = ""

if mode == "Demo mode":
    data = demo_data()
    source_label = "SIMULATED DATA"
    st.sidebar.info("Demo values are illustrative and are not readings from a real sensor.")

elif mode == "Blynk Cloud":
    st.sidebar.markdown("**Blynk connection**")
    token_from_secrets = ""
    try:
        token_from_secrets = st.secrets.get("BLYNK_AUTH_TOKEN", "")
    except Exception:
        pass
    token = st.sidebar.text_input(
        "Blynk Auth Token",
        value=token_from_secrets,
        type="password",
        help="You can also store this as BLYNK_AUTH_TOKEN in Streamlit Secrets.",
    )
    if st.sidebar.button("🔄 Fetch latest readings", type="primary", use_container_width=True):
        if not token:
            st.sidebar.error("Enter your Blynk Auth Token first.")
        else:
            try:
                st.session_state["blynk_data"] = read_blynk(token)
                st.session_state["blynk_time"] = datetime.now()
                st.sidebar.success("Latest values fetched.")
            except Exception as exc:
                st.sidebar.error(f"Could not read Blynk data: {exc}")
    data = st.session_state.get("blynk_data")
    source_label = "BLYNK CLOUD" if data else "NOT CONNECTED"
    if data:
        st.sidebar.caption(
            "Last fetch: " + st.session_state["blynk_time"].strftime("%d %b %Y, %I:%M:%S %p")
        )
    else:
        st.sidebar.warning("Connect and fetch data to display live device readings.")

else:
    st.sidebar.markdown("**CSV columns required**")
    st.sidebar.caption("timestamp, s1_temp, s1_hum, s2_temp, s2_hum")
    uploaded = st.sidebar.file_uploader("Upload sensor history CSV", type=["csv"])
    if uploaded is not None:
        try:
            history = pd.read_csv(uploaded)
            required = ["s1_temp", "s1_hum", "s2_temp", "s2_hum"]
            missing = [c for c in required if c not in history.columns]
            if missing:
                st.sidebar.error("Missing columns: " + ", ".join(missing))
                history = None
            elif len(history):
                last = history.iloc[-1]
                data = {
                    "s1_temp": float(last["s1_temp"]),
                    "s1_hum": float(last["s1_hum"]),
                    "s2_temp": float(last["s2_temp"]),
                    "s2_hum": float(last["s2_hum"]),
                    "status": str(last.get("status", "CSV data")),
                }
                source_label = "UPLOADED CSV"
        except Exception as exc:
            st.sidebar.error(f"Could not read CSV: {exc}")

# ------------------------- Main header -------------------------
st.markdown('<div class="main-title">IncuGuard Dashboard</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="sub-title">Two-sensor temperature and humidity monitoring</div>',
    unsafe_allow_html=True,
)

left, right = st.columns([3, 1])
with left:
    st.markdown("### Environment overview")
with right:
    if source_label:
        st.caption(f"DATA SOURCE · {source_label}")

if data is None:
    st.warning("No readings available. Choose Demo mode, connect Blynk Cloud, or upload a CSV file.")
    st.info("Blynk mapping used by this dashboard: V0 = Sensor 1 temperature, V1 = Sensor 1 humidity, V2 = Sensor 2 temperature, V3 = Sensor 2 humidity, V4 = combined status.")
    st.stop()

label, symbol = status_label(data["status"])
status_col = {"Normal": "green", "High": "orange", "Low": "orange",
              "Sensor error": "red", "Demo mode": "orange"}.get(label, "gray")

s1, s2 = st.columns(2)
with s1:
    st.markdown("#### Sensor 1")
    a, b = st.columns(2)
    a.metric("🌡️ Temperature", f'{data["s1_temp"]:.1f} °C')
    b.metric("💧 Humidity", f'{data["s1_hum"]:.1f} %')
with s2:
    st.markdown("#### Sensor 2")
    a, b = st.columns(2)
    a.metric("🌡️ Temperature", f'{data["s2_temp"]:.1f} °C')
    b.metric("💧 Humidity", f'{data["s2_hum"]:.1f} %')

st.markdown("### Device status")
st.markdown(
    f'<span class="status-pill">{symbol} {label}</span>',
    unsafe_allow_html=True,
)
st.caption(f"Device status text: {data['status']}")

# ------------------------- Charts -------------------------
st.markdown("### Reading comparison")
chart_col1, chart_col2 = st.columns(2)

if history is None:
    # A single latest sample is shown as a comparison, not fabricated history.
    plot_df = pd.DataFrame({
        "Sensor": ["Sensor 1", "Sensor 2"],
        "Temperature (°C)": [data["s1_temp"], data["s2_temp"]],
        "Humidity (%)": [data["s1_hum"], data["s2_hum"]],
    })
    with chart_col1:
        fig = go.Figure(go.Bar(
            x=plot_df["Sensor"], y=plot_df["Temperature (°C)"],
            text=plot_df["Temperature (°C)"].map(lambda x: f"{x:.1f} °C"),
            textposition="outside", name="Temperature"
        ))
        fig.update_layout(title="Temperature by sensor", height=320,
                          margin=dict(l=15, r=15, t=55, b=15),
                          yaxis_title="°C", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    with chart_col2:
        fig = go.Figure(go.Bar(
            x=plot_df["Sensor"], y=plot_df["Humidity (%)"],
            text=plot_df["Humidity (%)"].map(lambda x: f"{x:.1f}%"),
            textposition="outside", name="Humidity"
        ))
        fig.update_layout(title="Humidity by sensor", height=320,
                          margin=dict(l=15, r=15, t=55, b=15),
                          yaxis_title="%", showlegend=False)
        st.plotly_chart(fig, use_container_width=True)
    st.caption("Only the latest sample is available. A time-series trend appears when you upload a CSV containing multiple timestamped readings.")
else:
    if "timestamp" in history.columns:
        history["timestamp"] = pd.to_datetime(history["timestamp"], errors="coerce")
        history = history.dropna(subset=["timestamp"]).sort_values("timestamp")
        x_axis = "timestamp"
    else:
        history["Sample"] = range(1, len(history) + 1)
        x_axis = "Sample"
    with chart_col1:
        fig = go.Figure()
        fig.add_scatter(x=history[x_axis], y=history["s1_temp"], mode="lines+markers", name="Sensor 1")
        fig.add_scatter(x=history[x_axis], y=history["s2_temp"], mode="lines+markers", name="Sensor 2")
        fig.update_layout(title="Temperature history", height=340, yaxis_title="°C",
                          margin=dict(l=15, r=15, t=55, b=15))
        st.plotly_chart(fig, use_container_width=True)
    with chart_col2:
        fig = go.Figure()
        fig.add_scatter(x=history[x_axis], y=history["s1_hum"], mode="lines+markers", name="Sensor 1")
        fig.add_scatter(x=history[x_axis], y=history["s2_hum"], mode="lines+markers", name="Sensor 2")
        fig.update_layout(title="Humidity history", height=340, yaxis_title="%",
                          margin=dict(l=15, r=15, t=55, b=15))
        st.plotly_chart(fig, use_container_width=True)

# ------------------------- Data table -------------------------
st.markdown("### Current readings")
table = pd.DataFrame([
    {"Sensor": "Sensor 1", "Temperature (°C)": data["s1_temp"], "Humidity (%)": data["s1_hum"]},
    {"Sensor": "Sensor 2", "Temperature (°C)": data["s2_temp"], "Humidity (%)": data["s2_hum"]},
])
st.dataframe(table, use_container_width=True, hide_index=True)

if history is not None:
    st.markdown("### Uploaded history")
    st.dataframe(history, use_container_width=True, hide_index=True)
    st.download_button(
        "⬇️ Download uploaded data",
        history.to_csv(index=False).encode("utf-8"),
        file_name="incuguard_readings.csv",
        mime="text/csv",
    )

st.markdown("---")
st.markdown(
    '<div class="safe-note"><b>Educational prototype only.</b> IncuGuard is a monitoring demonstration, '
    'not a certified medical device. It does not control heating or humidity and must never be used '
    'with a baby or connected to a clinical incubator. Do not interpret the displayed values as clinical guidance.</div>',
    unsafe_allow_html=True,
)
st.caption("IncuGuard • ESP32 + 2 × DHT22 • Streamlit interface")
