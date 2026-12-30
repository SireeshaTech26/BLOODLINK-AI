"""Page 10: AI Matching Centre — Multi-Factor Donor Ranking & Explanations."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import matching
import notifications
import ui_components as ui

ui.init_page("AI Matching Centre | BloodLink AI", active_nav="AI Matching")

ui.render_hero(
    badge="Explainable AI Matching",
    title="AI Donor Matching Centre",
    subtitle="Evaluate compatible donors by proximity, blood group, consent, availability, and alert preference.",
)

requests_list = db.get_blood_requests()
donors = db.get_all_donors()

if not requests_list:
    ui.render_empty_state("No Blood Requests", "Submit a blood request in the Hospital Portal to run AI matching.", "users")
    ui.render_footer()
    st.stop()

col_ctrl1, col_ctrl2, col_ctrl3 = st.columns([2.0, 1.0, 1.0])
with col_ctrl1:
    req_map = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) — {r['hospital_name']} [{r['status']}]": r for r in requests_list}
    sel_req = req_map[st.selectbox("Select Blood Request", list(req_map.keys()))]
with col_ctrl2:
    max_km = st.slider("Max Radius (km)", 10, 500, 200, 10)
with col_ctrl3:
    pref_channel = st.selectbox("Channel Filter", notifications.ALERT_CHANNELS)

include_inelig = st.checkbox("Include donors in cooldown / without consent (diagnostic view)", value=False)
matches = matching.rank_donors_for_request(
    sel_req, donors, max_distance_km=float(max_km), include_ineligible=include_inelig, preferred_channel=pref_channel
)

s1, s2, s3 = st.columns(3)
with s1:
    ui.render_stat_card("Matched Donors", len(matches), f"Within {max_km} km radius", "users")
with s2:
    top_score = f"{matches[0]['match_score']}%" if matches else "—"
    ui.render_stat_card("Top Match Score", top_score, matches[0]["full_name"] if matches else "No match", "award")
with s3:
    exact_cnt = sum(1 for m in matches if m["compatibility_type"] == "Exact Match")
    ui.render_stat_card("Exact Blood Matches", exact_cnt, f"Target: {sel_req['blood_group']}", "activity")

ui.render_html("<div style='height:12px;'></div>")

if not matches:
    ui.render_empty_state("No Matching Donors", "Increase the search radius or enable diagnostic view to see more donors.", "users")
else:
    col_tbl, col_viz = st.columns([1.3, 1.0])
    with col_tbl:
        with st.container(border=True):
            st.markdown("#### Ranked Donor Matches")
            df_m = pd.DataFrame(matches)[
                ["donor_id", "full_name", "blood_group", "compatibility_type", "distance_km", "match_score", "eligible", "match_explanation"]
            ]
            df_m.columns = ["ID", "Donor", "Blood", "Type", "Dist (km)", "AI Score", "Eligible", "Explanation"]
            st.dataframe(df_m, width="stretch", hide_index=True, height=340)

    with col_viz:
        with st.container(border=True):
            st.markdown("#### Score Breakdown (Top 5 Donors)")
            top5 = matches[:5]
            names = [m["full_name"] for m in top5]
            fig = go.Figure(
                data=[
                    go.Bar(name="Proximity (35)", x=names, y=[m["score_breakdown"]["proximity"] for m in top5], marker_color="#101A2C"),
                    go.Bar(name="Compatibility (25)", x=names, y=[m["score_breakdown"]["compatibility"] for m in top5], marker_color="#D7263D"),
                    go.Bar(name="Recency (20)", x=names, y=[m["score_breakdown"]["recency"] for m in top5], marker_color="#D4AF37"),
                    go.Bar(name="Reliability+Pref (20)", x=names, y=[m["score_breakdown"]["reliability"] + m["score_breakdown"]["urgency_pref"] for m in top5], marker_color="#52607A"),
                ]
            )
            fig.update_layout(
                barmode="stack",
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#F8FAFC",
                font=dict(color="#101A2C", family="Inter, sans-serif"),
                margin=dict(l=16, r=16, t=20, b=20),
                height=340,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            )
            st.plotly_chart(fig, width="stretch")

ui.render_footer()
