"""Shared data loading, heat-zone logic and charts for the ThermoShift app."""
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DATA = Path(__file__).parent / "data"
CITIES = ["Bengaluru", "Hyderabad", "Delhi"]
DEFAULT_TH = {"caution": 28.0, "danger": 31.0, "halt": 33.0}  # PLACEHOLDERS - replace with NDMA/HAP values
CAP = {"safe": 1.0, "caution": 0.85, "danger": 0.50, "halt": 0.0}  # share of riders allowed to work
ORDERS_PER_RIDER_HOUR = 2.0
OPS_YEAR = 2026  # the simulated operations layer exists for this season only
DEFAULT_PARAMS = {  # ILLUSTRATIVE scenario levers, not empirical
    "allowance": 40.0, "cess": 2.0, "margin": 18.0, "p_incident": 0.0002, "incident_cost": 30000.0,
}
COLORS = {"safe": "#2E7D32", "caution": "#F9A825", "danger": "#EF6C00", "halt": "#C62828"}
ICON = {"safe": "🟢", "caution": "🟡", "danger": "🟠", "halt": "🔴"}
SHIFTS = {  # IST clock hours worked, per shift pattern
    "Lunch+Dinner": list(range(11, 15)) + list(range(18, 22)),
    "Midday-Afternoon": list(range(11, 17)),
    "Evening-Night": list(range(17, 23)),
    "Split": list(range(10, 13)) + list(range(17, 21)),
}


# ------------------------------------------------------------------ data
@st.cache_data
def load_weather():
    df = pd.read_csv(DATA / "weather_hourly.csv", parse_dates=["timestamp_ist"])
    df["day"] = df.timestamp_ist.dt.normalize()
    return df.sort_values(["city", "timestamp_ist"]).reset_index(drop=True)


@st.cache_data
def load_ops():
    df = pd.read_csv(DATA / "ops_zone_hourly.csv", parse_dates=["timestamp_ist"])
    df["day"] = df.timestamp_ist.dt.normalize()
    return df


@st.cache_data
def load_roster():
    return pd.read_csv(DATA / "rider_roster.csv")


@st.cache_data
def load_duty():
    return pd.read_csv(DATA / "rider_duty_daily.csv", parse_dates=["date"])


# ------------------------------------------------------------------ session state
def init_state():
    st.session_state.setdefault("th", dict(DEFAULT_TH))
    st.session_state.setdefault("params", dict(DEFAULT_PARAMS))


def threshold_controls():
    """Sidebar controls shared by all pages. Returns a valid threshold dict."""
    init_state()
    th = st.session_state["th"]
    st.sidebar.subheader("Heat-zone thresholds (WBGT °C)")
    st.sidebar.caption("Placeholders: replace with the NDMA / Heat Action Plan values you cite.")
    for k in ["caution", "danger", "halt"]:
        st.sidebar.number_input(k.capitalize() + " ≥", min_value=15.0, max_value=45.0, step=0.5, value=float(th[k]),
                                key=f"w_th_{k}", on_change=_set_th, args=(k,))
    th = st.session_state["th"]
    if not (th["caution"] < th["danger"] < th["halt"]):
        st.sidebar.error("Thresholds must increase: caution < danger < halt. Using defaults.")
        return dict(DEFAULT_TH)
    return dict(th)


def _set_th(k):
    st.session_state["th"][k] = st.session_state[f"w_th_{k}"]


def param_controls():
    """Sidebar scenario levers (illustrative). Returns dict."""
    init_state()
    p = st.session_state["params"]
    st.sidebar.subheader("Scenario levers (illustrative)")
    spec = [("allowance", "Welfare allowance (₹ per locked rider-hour)", 0.0, 200.0, 5.0),
            ("cess", "Climate Cess (₹ per order in a heat zone)", 0.0, 20.0, 0.5),
            ("margin", "Contribution margin (₹ per order)", 0.0, 100.0, 1.0),
            ("p_incident", "Incident probability per exposed rider-hour", 0.0, 0.01, 0.0001),
            ("incident_cost", "Cost per heat-illness incident (₹)", 0.0, 500000.0, 5000.0)]
    for k, label, lo, hi, step in spec:
        st.sidebar.number_input(label, min_value=lo, max_value=hi, step=step, value=float(p[k]), key=f"w_p_{k}",
                                on_change=_set_p, args=(k,), format="%.4f" if k == "p_incident" else "%.2f")
    return dict(st.session_state["params"])


def _set_p(k):
    st.session_state["params"][k] = st.session_state[f"w_p_{k}"]


# ------------------------------------------------------------------ logic
def zone_of(w, th):
    w = np.asarray(w, dtype=float)
    return np.select([w >= th["halt"], w >= th["danger"], w >= th["caution"]], ["halt", "danger", "caution"], "safe")


def zone_scalar(w, th):
    return str(zone_of([w], th)[0])


def rest_minutes(zone):
    return int(round((1 - CAP[zone]) * 60))


def real_share(df):
    return float(df.data_source.str.startswith("real").mean())


def recompute_ops(ops, th):
    """Re-apply the heat policy to the simulated operations table with the current thresholds."""
    o = ops.copy()
    o["heat_zone"] = zone_of(o.wbgt_zone_c.values, th)
    cf = o.heat_zone.map(CAP).values
    o["riders_active_thermoshift"] = np.floor(o.riders_online_baseline.values * cf + 1e-9).astype(int)
    o["rider_hours_locked"] = o.riders_online_baseline - o.riders_active_thermoshift
    o["orders_served_baseline"] = np.minimum(o.demand_orders, o.riders_online_baseline * ORDERS_PER_RIDER_HOUR).round().astype(int)
    o["orders_served_thermoshift"] = np.minimum(o.demand_orders, o.riders_active_thermoshift * ORDERS_PER_RIDER_HOUR).round().astype(int)
    hot = o.heat_zone.isin(["danger", "halt"]).values
    o["exposed_rider_hours_baseline"] = np.where(hot, o.riders_online_baseline, 0)
    o["exposed_rider_hours_thermoshift"] = np.where(hot, o.riders_active_thermoshift, 0)
    return o


def economics(o, p):
    served_b, served_t = o.orders_served_baseline.sum(), o.orders_served_thermoshift.sum()
    locked = o.rider_hours_locked.sum()
    expo_b, expo_t = o.exposed_rider_hours_baseline.sum(), o.exposed_rider_hours_thermoshift.sum()
    cess_orders = o.loc[o.heat_zone != "safe", "orders_served_thermoshift"].sum()
    d = {
        "demand": int(o.demand_orders.sum()), "served_baseline": int(served_b), "served_thermoshift": int(served_t),
        "orders_lost": int(served_b - served_t), "locked_hours": int(locked),
        "exposed_baseline": int(expo_b), "exposed_thermoshift": int(expo_t),
    }
    d["allowance"] = locked * p["allowance"]
    d["cess"] = cess_orders * p["cess"]
    d["margin_lost"] = d["orders_lost"] * p["margin"]
    d["incidents_avoided"] = (expo_b - expo_t) * p["p_incident"]
    d["liability_saved"] = d["incidents_avoided"] * p["incident_cost"]
    d["net"] = d["liability_saved"] + d["cess"] - d["allowance"] - d["margin_lost"]
    return d


def warning_blocks(city_df, th, level="danger"):
    """Consecutive runs of hours at or above a heat level."""
    d = city_df.sort_values("timestamp_ist").reset_index(drop=True)
    hot = d.wbgt_c >= th[level]
    contiguous = d.timestamp_ist.diff() == pd.Timedelta(hours=1)
    starts = hot & ~(hot.shift(fill_value=False) & contiguous)
    d = d.assign(run=starts.cumsum())[hot]
    if d.empty:
        return pd.DataFrame(columns=["start", "end", "hours", "peak_wbgt_c", "worst_zone"])
    out = d.groupby("run").agg(start=("timestamp_ist", "min"), end=("timestamp_ist", "max"),
                               hours=("wbgt_c", "size"), peak_wbgt_c=("wbgt_c", "max")).reset_index(drop=True)
    out["worst_zone"] = zone_of(out.peak_wbgt_c.values, th)
    out["peak_wbgt_c"] = out.peak_wbgt_c.round(1)
    return out.sort_values("start").reset_index(drop=True)


def next_time_below(city_df, now, limit):
    """First timestamp after `now` with WBGT below `limit` (replay look-ahead; not a forecast)."""
    nxt = city_df[(city_df.timestamp_ist > now) & (city_df.wbgt_c < limit)]
    return None if nxt.empty else nxt.iloc[0].timestamp_ist


# ------------------------------------------------------------------ charts
ZMIN, ZMAX = 18.0, 40.0


def _colorscale(th, discrete):
    if not discrete:
        return [[0, "#2E7D32"], [0.33, "#F9A825"], [0.66, "#EF6C00"], [1, "#C62828"]]
    f = [min(max((th[k] - ZMIN) / (ZMAX - ZMIN), 0.001), 0.999) for k in ["caution", "danger", "halt"]]
    c = COLORS
    return [[0, c["safe"]], [f[0], c["safe"]], [f[0], c["caution"]], [f[1], c["caution"]],
            [f[1], c["danger"]], [f[2], c["danger"]], [f[2], c["halt"]], [1, c["halt"]]]


def day_hour_heatmap(df, th, discrete=True, now=None, title=""):
    """City-hour heatmap: one row per day, one column per IST hour, colour = WBGT."""
    z = df.pivot_table(index="day", columns="hour_ist", values="wbgt_c", aggfunc="mean").sort_index()
    t = df.pivot_table(index="day", columns="hour_ist", values="temp_c", aggfunc="mean").reindex(index=z.index, columns=z.columns)
    ylab = [d.strftime("%d %b %Y") for d in z.index]
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[f"{h:02d}:00" for h in z.columns], y=ylab, customdata=t.values,
        zmin=ZMIN, zmax=ZMAX, colorscale=_colorscale(th, discrete),
        hovertemplate="%{y} %{x} IST<br>WBGT %{z:.1f} °C<br>Air temp %{customdata:.1f} °C<extra></extra>",
        colorbar=dict(title="WBGT °C")))
    if now is not None:
        d = pd.Timestamp(now).normalize()
        if d in z.index:
            fig.add_trace(go.Scatter(x=[f"{pd.Timestamp(now).hour:02d}:00"], y=[d.strftime("%d %b %Y")], mode="markers",
                                     marker=dict(symbol="square-open", size=16, line=dict(color="black", width=3)),
                                     name="Replay time", hoverinfo="skip"))
    fig.update_yaxes(autorange="reversed", title="Date")
    fig.update_xaxes(title="Hour of day (IST, hour-ending :30)")
    fig.update_layout(title=title, height=max(340, 13 * len(z) + 140), margin=dict(l=10, r=10, t=50, b=10), showlegend=False)
    return fig


def year_hour_heatmap(df, th, level="danger", title=""):
    """Share of days (%) at or above a heat level, by hour of day and year."""
    d = df.assign(hot=(df.wbgt_c >= th[level]).astype(float))
    z = d.pivot_table(index="year", columns="hour_ist", values="hot", aggfunc="mean").sort_index() * 100
    fig = go.Figure(go.Heatmap(
        z=z.values, x=[f"{h:02d}:00" for h in z.columns], y=[str(y) for y in z.index], zmin=0, zmax=100,
        colorscale="YlOrRd", hovertemplate="%{y} %{x} IST<br>%{z:.0f}% of days<extra></extra>",
        colorbar=dict(title=f"% days ≥ {level}")))
    fig.update_yaxes(autorange="reversed", title="Year")
    fig.update_xaxes(title="Hour of day (IST)")
    fig.update_layout(title=title, height=360, margin=dict(l=10, r=10, t=50, b=10))
    return fig


def provenance_notice(df, city):
    share = real_share(df)
    if share >= 0.99:
        st.success(f"{city}: weather is real ERA5-Land reanalysis (Copernicus / ECMWF).")
    else:
        st.warning(f"{city}: only {share:.0%} of hours are real ERA5 values; the rest is synthetic, anchored to real values. "
                   "Replace with real ERA5-Land downloads before drawing conclusions.")
