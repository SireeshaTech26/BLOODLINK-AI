"""Page 9: Admin Dashboard — Platform Oversight & NGO Verification Controls."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import database as db
import ui_components as ui

metrics = ui.init_page("Admin Dashboard | BloodLink AI", active_nav="Admin Dashboard")

ui.render_hero(
    badge="Platform Governance",
    title="Admin Oversight Dashboard",
    subtitle="Manage authorised NGOs, monitor hospital & donor capacity, and audit request lifecycle metrics.",
)

auth_user = st.session_state.get("auth_user")
if not auth_user or auth_user.get("role") != "admin":
    st.info("Sign in with an Administrator account (Demo: `admin@bloodlink.example.org` / `Admin@123`).")
    with st.form("admin_login_form"):
        a_email = st.text_input("Admin Email", value="admin@bloodlink.example.org")
        a_pass = st.text_input("Password", type="password", value="Admin@123")
        if st.form_submit_button("Sign In as Admin", width="stretch"):
            u = db.authenticate_user(a_email, a_pass, expected_role="admin")
            if u:
                st.session_state["auth_user"] = u
                st.rerun()
            else:
                st.error("Invalid administrator credentials.")
    ui.render_footer()
    st.stop()

ngos = db.get_all_ngos()
hospitals = db.get_all_hospitals()
requests_list = db.get_blood_requests()
verified_ngos = sum(1 for n in ngos if n["admin_verified"])

s1, s2, s3, s4 = st.columns(4)
with s1:
    ui.render_stat_card("Authorised NGOs", verified_ngos, f"{len(ngos)} total registered", "shield")
with s2:
    ui.render_stat_card("Partner Hospitals", len(hospitals), "Licensed demo facilities", "hospital")
with s3:
    ui.render_stat_card("Pending NGO Review", metrics["pending_verifications"], f"{metrics['active_requests']} active requests", "activity")
with s4:
    ui.render_stat_card("Notifications Sent", metrics["alerts_sent"], f"{metrics['unread_alerts']} unread", "bell")

ui.render_html("<div style='height:12px;'></div>")

col_ngo, col_chart = st.columns([1.2, 1.0])

with col_ngo:
    with st.container(border=True):
        st.markdown("#### NGO Authorisation Controls")
        if not ngos:
            ui.render_empty_state("No NGOs Registered", "Partner NGOs will appear here for admin approval.", "shield")
        else:
            for n in ngos:
                c1, c2, c3 = st.columns([2.2, 1.0, 1.0])
                c1.write(f"**{n['name']}** (`{n['registration_number']}`) — {n['city']}")
                c2.write("Verified" if n["admin_verified"] else "Pending")
                lbl = "Revoke" if n["admin_verified"] else "Approve"
                if c3.button(lbl, key=f"admin_page_ngo_{n['id']}", width="stretch"):
                    db.set_ngo_admin_verification(n["id"], not bool(n["admin_verified"]))
                    st.rerun()

with col_chart:
    with st.container(border=True):
        st.markdown("#### Request Status Breakdown")
        status_counts: dict[str, int] = {}
        for r in requests_list:
            status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
        if status_counts:
            fig = go.Figure(
                data=[
                    go.Bar(
                        x=list(status_counts.keys()),
                        y=list(status_counts.values()),
                        marker_color=["#101A2C", "#D7263D", "#D4AF37", "#1C2B45", "#52607A"][: len(status_counts)],
                    )
                ]
            )
            fig.update_layout(
                paper_bgcolor="#FFFFFF",
                plot_bgcolor="#F8FAFC",
                font=dict(color="#101A2C", family="Inter, sans-serif"),
                margin=dict(l=16, r=16, t=20, b=20),
                height=290,
            )
            st.plotly_chart(fig, width="stretch")
        else:
            ui.render_empty_state("No Requests", "Request status analytics will appear here.", "activity")

st.markdown("#### Registered Hospitals Overview")
if hospitals:
    df_h = pd.DataFrame(hospitals)[["id", "name", "city", "state", "contact_person", "license_number", "verified_hospital"]]
    df_h.columns = ["ID", "Hospital", "City", "State", "Contact", "License", "Verified"]
    st.dataframe(df_h, width="stretch", hide_index=True)

ui.render_footer()
