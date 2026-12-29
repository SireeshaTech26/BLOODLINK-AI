"""BloodLink AI — Landing Page & Command Center."""

from __future__ import annotations

from pathlib import Path
import folium
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
from streamlit_folium import st_folium

import database as db

st.set_page_config(
    page_title="BloodLink AI | Intelligent Blood Donation Coordination",
    page_icon="🩸",
    layout="wide",
    initial_sidebar_state="expanded",
)

db.init_db()

css_path = Path(__file__).resolve().parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

metrics = db.get_dashboard_metrics()

# Sidebar
with st.sidebar:
    st.markdown("### <span class='heartbeat-icon'>🩸</span> BLOODLINK AI", unsafe_allow_html=True)
    st.caption("Intelligent Blood Donation Coordination Through AI.")
    if metrics["unread_alerts"] > 0:
        st.markdown(f"<div class='notif-glow-badge'>🔔 {metrics['unread_alerts']} Unread Demo Alert(s)</div>", unsafe_allow_html=True)
        st.markdown("<br>", unsafe_allow_html=True)

    user_session = st.session_state.get("auth_user")
    if user_session:
        st.success(f"{user_session['role'].upper()}: {user_session['display_name']}")
        if st.button("Sign Out", use_container_width=True):
            st.session_state.pop("auth_user", None)
            st.session_state.pop("donor_id", None)
            st.rerun()
    else:
        st.info(
            "**Demo Accounts (Fictional)**\n"
            "- Donor: `aarav.sharma@example.org` / `Donor@123`\n"
            "- Hospital: `deccan.pulse@example.org` / `Hospital@123`\n"
            "- NGO: `redshield.ngo@example.org` / `Ngo@123`"
        )

# Animated Hero Landing Banner
st.markdown(
    """
    <div class="bloodlink-hero">
        <h1><span class="heartbeat-icon">🩸</span> BLOODLINK AI</h1>
        <p><span class="gold-accent">Intelligent Blood Donation Coordination Through AI.</span>
        Connecting donors, hospitals, and authorised NGOs with human-verified smart alerts,
        multilingual LIFE AI voice assistance, and low-network resilience.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

# Animated KPI Counters from SQLite
c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>Verified Donors</div>"
        f"<div class='metric-value'>{metrics['total_donors']}</div>"
        f"<div class='metric-sub'>{metrics['available_donors']} consented & ready</div></div>",
        unsafe_allow_html=True,
    )
with c2:
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>Active Requests</div>"
        f"<div class='metric-value'>{metrics['active_requests']}</div>"
        f"<div class='metric-sub'>{metrics['pending_verifications']} awaiting NGO review</div></div>",
        unsafe_allow_html=True,
    )
with c3:
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>Smart Alerts</div>"
        f"<div class='metric-value'>{metrics['alerts_sent']}</div>"
        f"<div class='metric-sub'>{metrics['unread_alerts']} unread • 100% human-verified</div></div>",
        unsafe_allow_html=True,
    )
with c4:
    st.markdown(
        f"<div class='metric-card'><div class='metric-label'>Demo Certificates</div>"
        f"<div class='metric-value'>{metrics['certificates_issued']}</div>"
        f"<div class='metric-sub'>{metrics['fulfilled_requests']} requests fulfilled</div></div>",
        unsafe_allow_html=True,
    )

st.markdown("<br>", unsafe_allow_html=True)

donors = db.get_all_donors()
hospitals = db.get_all_hospitals()
requests_list = db.get_blood_requests()

col_chart, col_map = st.columns([1.05, 1.15])

with col_chart:
    st.markdown("#### 📊 Blood Group Supply vs. Active Demand")
    donor_counts = {bg: 0 for bg in db.VALID_BLOOD_GROUPS}
    for d in donors:
        if d["is_available"] and d.get("alert_consent", 1):
            donor_counts[d["blood_group"]] = donor_counts.get(d["blood_group"], 0) + 1

    demand_counts = {bg: 0 for bg in db.VALID_BLOOD_GROUPS}
    for r in requests_list:
        if r["status"] not in ("Fulfilled", "Rejected"):
            demand_counts[r["blood_group"]] = demand_counts.get(r["blood_group"], 0) + int(r["units_needed"])

    fig = go.Figure(
        data=[
            go.Bar(name="Available Donors", x=list(db.VALID_BLOOD_GROUPS), y=[donor_counts[b] for b in db.VALID_BLOOD_GROUPS], marker_color="#FBBF24"),
            go.Bar(name="Requested Units", x=list(db.VALID_BLOOD_GROUPS), y=[demand_counts[b] for b in db.VALID_BLOOD_GROUPS], marker_color="#E11D48"),
        ]
    )
    fig.update_layout(
        barmode="group",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(15, 27, 56, 0.5)",
        font=dict(color="#F8FAFC"),
        margin=dict(l=20, r=20, t=25, b=25),
        height=330,
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig, use_container_width=True)

with col_map:
    st.markdown("#### 🗺️ Approximate Demo Network Map (Hospitals & Donors)")
    m = folium.Map(location=[18.5, 78.5], zoom_start=5, tiles="CartoDB dark_matter")
    for h in hospitals:
        folium.Marker(
            location=[h["latitude"], h["longitude"]],
            popup=f"🏥 {h['name']} ({h['city']})",
            icon=folium.Icon(color="blue", icon="plus-sign"),
        ).add_to(m)
    for d in donors:
        folium.CircleMarker(
            location=[d["latitude"], d["longitude"]],
            radius=6,
            color="#E11D48" if d["is_available"] else "#64748B",
            fill=True,
            fill_opacity=0.8,
            popup=f"🩸 {d['blood_group']} Donor ({d['city']})",
        ).add_to(m)
    st_folium(m, width=None, height=330, returned_objects=[])

st.markdown("#### 🏥 Recent Blood Requests (Privacy-Protected)")
if requests_list:
    df_req = pd.DataFrame(requests_list)[
        ["id", "hospital_name", "blood_group", "units_needed", "urgency", "city", "status", "ai_risk_score"]
    ].head(6)
    df_req.columns = ["ID", "Hospital", "Blood", "Units", "Urgency", "City", "Status", "AI Risk"]
    st.dataframe(df_req, use_container_width=True, hide_index=True)

st.markdown("#### 🧭 Role-Based Navigation")
n1, n2, n3, n4 = st.columns(4)
with n1:
    st.markdown("<div class='glass-card'><b>🩸 Donors</b><br><span style='color:#94A3B8;font-size:0.85rem;'>Page 1 & 4: Register, consent, manage alerts & voice readout.</span></div>", unsafe_allow_html=True)
with n2:
    st.markdown("<div class='glass-card'><b>🏥 Hospitals</b><br><span style='color:#94A3B8;font-size:0.85rem;'>Page 2: Submit requests, view AI matches & donor responses.</span></div>", unsafe_allow_html=True)
with n3:
    st.markdown("<div class='glass-card'><b>🛡️ Authorised NGOs</b><br><span style='color:#94A3B8;font-size:0.85rem;'>Page 3 & 5: Review AI risk/duplicates & approve alerts.</span></div>", unsafe_allow_html=True)
with n4:
    st.markdown("<div class='glass-card'><b>🎙️ LIFE AI & Offline</b><br><span style='color:#94A3B8;font-size:0.85rem;'>Page 6, 7 & 8: 5-language voice, certificates & offline sync.</span></div>", unsafe_allow_html=True)
