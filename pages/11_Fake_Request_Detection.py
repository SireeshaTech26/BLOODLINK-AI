"""Page 11: Fake Request Detection & Duplicate Screening Console."""

from __future__ import annotations

import json
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import ui_components as ui

ui.init_page("Fake Request Detection | BloodLink AI", active_nav="Fake Detection")

ui.render_hero(
    badge="AI Risk & Duplicate Screening",
    title="Fake Request & Duplicate Detection",
    subtitle="Advisory AI anomaly scoring and TF-IDF duplicate detection. Authorised human NGO verification is always required.",
)

requests_list = db.get_blood_requests()
dup_flags = db.get_duplicate_flags()

high_risk = [r for r in requests_list if float(r.get("ai_risk_score", 0)) >= 60]
mod_risk = [r for r in requests_list if 30 <= float(r.get("ai_risk_score", 0)) < 60]
low_risk = [r for r in requests_list if float(r.get("ai_risk_score", 0)) < 30]

s1, s2, s3, s4 = st.columns(4)
with s1:
    ui.render_stat_card("High Risk Flags", len(high_risk), "Score >= 60 (Human review)", "shield")
with s2:
    ui.render_stat_card("Moderate Risk", len(mod_risk), "Score 30–59", "activity")
with s3:
    ui.render_stat_card("Low Risk", len(low_risk), "Score < 30", "users")
with s4:
    ui.render_stat_card("Duplicate Flags", len(dup_flags), "Cross-checked requests", "bell")

ui.render_html("<div style='height:12px;'></div>")

col_chart, col_dups = st.columns([1.0, 1.25])

with col_chart:
    with st.container(border=True):
        st.markdown("#### AI Risk Score by Request")
        if requests_list:
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=[f"Req #{r['id']}" for r in requests_list],
                        y=[float(r.get("ai_risk_score", 0)) for r in requests_list],
                        marker_color=[
                            "#D7263D" if float(r.get("ai_risk_score", 0)) >= 60
                            else "#D4AF37" if float(r.get("ai_risk_score", 0)) >= 30
                            else "#101A2C"
                            for r in requests_list
                        ],
                    )
                ]
            )
            fig.update_layout(
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#F8FAFC",
                font=dict(color="#101A2C", family="Inter, sans-serif"),
                yaxis=dict(range=[0, 100], title="Risk Score (0-100)"),
                margin=dict(l=16, r=16, t=20, b=20),
                height=300,
            )
            st.plotly_chart(fig, width="stretch")
        else:
            ui.render_empty_state("No Requests", "Risk scores will appear once blood requests exist.", "shield")

with col_dups:
    with st.container(border=True):
        st.markdown("#### Duplicate Request Flags")
        if dup_flags:
            df_d = pd.DataFrame(dup_flags)[["id", "request_id", "matched_request_id", "similarity_score", "reason", "resolution", "reviewed_by"]]
            df_d.columns = ["ID", "Req", "Matches Req", "Similarity %", "Reason", "Resolution", "Reviewed By"]
            st.dataframe(df_d, width="stretch", hide_index=True, height=300)
        else:
            ui.render_empty_state("No Duplicate Flags", "No suspicious duplicate blood requests detected.", "shield")

st.markdown("#### Suspicious Indicators & Human Verification Status")
if requests_list:
    rows = []
    for r in requests_list:
        inds = json.loads(r.get("ai_indicators") or "[]")
        rows.append(
            {
                "Request ID": r["id"],
                "Hospital": r["hospital_name"],
                "Blood": r["blood_group"],
                "Units": r["units_needed"],
                "Risk Score": r.get("ai_risk_score", 0),
                "Indicators": "; ".join(inds) if inds else "None",
                "Review Status": r["status"],
                "Human Decision By": r.get("ngo_verified_by") or "Pending Human Review",
            }
        )
    st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

ui.render_footer()
