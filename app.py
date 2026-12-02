import plotly.graph_objects as go
import streamlit as st

from utils import CITIES, OPS_YEAR, ZMAX, ZMIN, _colorscale, load_weather, real_share, threshold_controls

st.set_page_config(page_title="ThermoShift", page_icon="🌡️", layout="wide")
th = threshold_controls()
w = load_weather()

st.title("🌡️ ThermoShift")
st.caption("Climate-resilient workforce governance and automated shift mitigation for outdoor gig workers, "
           "driven by hourly wet-bulb globe temperature (WBGT).")

c1, c2, c3 = st.columns(3)
c1.page_link("pages/1_Manager_Dashboard.py", label="Manager dashboard", icon="📊")
c2.page_link("pages/2_Rider_App.py", label="Rider app", icon="🛵")
c3.page_link("pages/3_Customer_Panel.py", label="Customer checkout", icon="🛒")

st.subheader("Average WBGT by city and hour of day (May–June, 2019–2026)")
z = w.pivot_table(index="city", columns="hour_ist", values="wbgt_c", aggfunc="mean").reindex(CITIES)
fig = go.Figure(go.Heatmap(z=z.values, x=[f"{h:02d}:00" for h in z.columns], y=z.index, zmin=ZMIN, zmax=ZMAX,
                           colorscale=_colorscale(th, True),
                           hovertemplate="%{y} %{x} IST<br>mean WBGT %{z:.1f} °C<extra></extra>",
                           colorbar=dict(title="WBGT °C")))
fig.update_yaxes(autorange="reversed")
fig.update_xaxes(title="Hour of day (IST)")
fig.update_layout(height=260, margin=dict(l=10, r=10, t=10, b=10))
st.plotly_chart(fig, width="stretch")
st.caption("Colour bands follow the heat-zone thresholds in the sidebar: green safe, yellow caution, orange danger, red halt.")

st.subheader("Data provenance")
rows = []
for c in CITIES:
    d = w[w.city == c]
    rows.append({"City": c, "Hours": len(d), "Years": f"{d.year.min()}–{d.year.max()}",
                 "Real (ERA5 / ERA5-Land)": f"{real_share(d):.0%}", "Synthetic (anchored)": f"{1 - real_share(d):.0%}"})
st.dataframe(rows, hide_index=True, width="stretch")

st.info(
    "**How to read this app.** Weather is ERA5-Land / ERA5 reanalysis (Copernicus, ECMWF), not station data; "
    "Bengaluru is fully real, Hyderabad and Delhi are mostly synthetic until real downloads are added. "
    "'Live' status is a **replay of historical hours**, not a forecast. "
    f"Orders, riders and zones are **simulated** and exist for May–June {OPS_YEAR} only. "
    "Thresholds and money levers are placeholders and illustrations that you can change in the sidebar."
)
