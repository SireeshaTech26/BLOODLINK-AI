"""BloodLink AI — Premium Healthcare SaaS Landing & Command Center."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import ui_components as ui

metrics = ui.init_page("BloodLink AI | Intelligent Blood Donation Coordination", active_nav="Command Center")

ui.render_hero(
    badge="AI-Assisted Healthcare Coordination",
    title="BLOODLINK AI",
    subtitle=(
        "Intelligent Blood Donation Coordination Through AI. Connecting verified donors, "
        "hospitals, and authorised NGOs with human-in-the-loop verification, multilingual LIFE AI "
        "voice guidance, and low-network resilience."
    ),
    show_heartbeat=True,
)

# Clear Login & Register Action Bar
cta1, cta2, cta3, cta4 = st.columns(4)
with cta1:
    if st.button("Donor Login", width="stretch"):
        st.switch_page("pages/1_Donor_Registration.py")
with cta2:
    if st.button("Register as Donor", width="stretch"):
        st.switch_page("pages/1_Donor_Registration.py")
with cta3:
    if st.button("Hospital Portal", width="stretch"):
        st.switch_page("pages/2_Hospital_Dashboard.py")
with cta4:
    if st.button("NGO & Admin Console", width="stretch"):
        st.switch_page("pages/3_NGO_Dashboard.py")

ui.render_html("<div style='height:8px;'></div>")

# Consistent Statistics Cards from SQLite
s1, s2, s3, s4 = st.columns(4)
with s1:
    ui.render_stat_card("Verified Donors", metrics["total_donors"], f"{metrics['available_donors']} consented & ready", "users")
with s2:
    ui.render_stat_card("Active Requests", metrics["active_requests"], f"{metrics['pending_verifications']} awaiting NGO review", "activity")
with s3:
    ui.render_stat_card("Smart Alerts", metrics["alerts_sent"], f"{metrics['unread_alerts']} unread • Human-verified", "bell")
with s4:
    ui.render_stat_card("Demo Certificates", metrics["certificates_issued"], f"{metrics['fulfilled_requests']} requests fulfilled", "award")

ui.render_html("<div style='height:12px;'></div>")

donors = db.get_all_donors()
hospitals = db.get_all_hospitals()
requests_list = db.get_blood_requests()

col_chart, col_map = st.columns([1.05, 1.15])

with col_chart:
    with st.container(border=True):
        st.markdown("#### Blood Group Supply vs. Active Demand")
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
                go.Bar(name="Available Donors", x=list(db.VALID_BLOOD_GROUPS), y=[donor_counts[b] for b in db.VALID_BLOOD_GROUPS], marker_color="#101A2C"),
                go.Bar(name="Requested Units", x=list(db.VALID_BLOOD_GROUPS), y=[demand_counts[b] for b in db.VALID_BLOOD_GROUPS], marker_color="#D7263D"),
            ]
        )
        fig.update_layout(
            barmode="group",
            paper_bgcolor="#FFFFFF",
            plot_bgcolor="#F8FAFC",
            font=dict(color="#101A2C", family="Inter, sans-serif"),
            margin=dict(l=16, r=16, t=28, b=20),
            height=320,
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig, width="stretch")

with col_map:
    with st.container(border=True):
        st.markdown("#### Approximate Demo Network Map")
        map_fig = go.Figure()
        if hospitals:
            map_fig.add_trace(
                go.Scattergeo(
                    lat=[h["latitude"] for h in hospitals],
                    lon=[h["longitude"] for h in hospitals],
                    text=[f"Hospital: {h['name']} ({h['city']})" for h in hospitals],
                    mode="markers",
                    name="Hospitals",
                    marker=dict(size=12, color="#101A2C", symbol="square", line=dict(width=1.5, color="#D4AF37")),
                )
            )
        if donors:
            map_fig.add_trace(
                go.Scattergeo(
                    lat=[d["latitude"] for d in donors],
                    lon=[d["longitude"] for d in donors],
                    text=[f"{d['blood_group']} Donor ({d['city']})" for d in donors],
                    mode="markers",
                    name="Donors",
                    marker=dict(
                        size=9,
                        color=["#D7263D" if d["is_available"] else "#64748B" for d in donors],
                        line=dict(width=1, color="#FFFFFF"),
                    ),
                )
            )
        map_fig.update_geos(
            scope="asia",
            center=dict(lat=20.5, lon=78.9),
            projection_scale=3.4,
            showland=True,
            landcolor="#F1F5F9",
            showcountries=True,
            countrycolor="#CBD5E1",
            showcoastlines=True,
            coastlinecolor="#94A3B8",
            showocean=True,
            oceancolor="#E2E8F0",
            bgcolor="#FFFFFF",
        )
        map_fig.update_layout(
            margin=dict(l=0, r=0, t=10, b=0),
            height=320,
            paper_bgcolor="#FFFFFF",
            font=dict(color="#101A2C", family="Inter, sans-serif"),
            legend=dict(orientation="h", yanchor="bottom", y=1.01, xanchor="right", x=1),
        )
        st.plotly_chart(map_fig, width="stretch")

# Feature Cards with Clean SVG Icons
st.markdown("#### Core Platform Capabilities")
f1, f2, f3, f4 = st.columns(4)
with f1:
    ui.render_html(f"<div class='saas-card'>{ui.ICONS['hospital']}<h4>Hospital & AI Matching</h4><p>Submit blood requisitions with explainable donor matching and duplicate/risk screening.</p></div>")
with f2:
    ui.render_html(f"<div class='saas-card'>{ui.ICONS['shield']}<h4>Human NGO Verification</h4><p>Every request requires authorised NGO human verification before any donor alerts are issued.</p></div>")
with f3:
    ui.render_html(f"<div class='saas-card'>{ui.ICONS['mic']}<h4>LIFE AI Voice Assistant</h4><p>Multilingual voice and chat guidance in English, Hindi, Tamil, Telugu, and Kannada.</p></div>")
with f4:
    ui.render_html(f"<div class='saas-card'>{ui.ICONS['wifi']}<h4>Low-Network Resilience</h4><p>Lightweight offline drafting with IndexedDB caching and duplicate-safe synchronization.</p></div>")

st.markdown("#### Recent Blood Requests (Privacy-Protected)")
if requests_list:
    df_req = pd.DataFrame(requests_list)[
        ["id", "hospital_name", "blood_group", "units_needed", "urgency", "city", "status", "ai_risk_score"]
    ].head(6)
    df_req.columns = ["ID", "Hospital", "Blood", "Units", "Urgency", "City", "Status", "AI Risk"]
    st.dataframe(df_req, width="stretch", hide_index=True)
else:
    ui.render_empty_state("No Blood Requests", "Submitted hospital requests will appear here.", "activity")

ui.render_footer()
