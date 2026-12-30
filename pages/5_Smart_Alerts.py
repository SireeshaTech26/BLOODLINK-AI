"""Page 5: Smart Blood Alerts Dispatch Center (Simulated Demo Mode)."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import matching
import notifications
import ui_components as ui

ui.init_page("Smart Alerts | BloodLink AI", active_nav="Smart Alerts")

ui.render_hero(
    badge="Simulated Alert Dispatch",
    title="Smart Blood Alerts Center",
    subtitle="Human-verified, consent-enforced, duplicate-protected donor alerting with AI match explanations.",
)

auth_user = st.session_state.get("auth_user")
if not auth_user or auth_user.get("role") not in ("ngo", "admin"):
    st.info("Authorised NGO or Admin sign-in required to dispatch alerts (Demo NGO: `redshield.ngo@example.org` / `Ngo@123`).")
    with st.form("alerts_auth_form"):
        u_email = st.text_input("NGO / Admin Email", value="redshield.ngo@example.org")
        u_pass = st.text_input("Password", type="password", value="Ngo@123")
        if st.form_submit_button("Sign In to Dispatch Center", width="stretch"):
            u = db.authenticate_user(u_email, u_pass)
            if u and u["role"] in ("ngo", "admin"):
                st.session_state["auth_user"] = u
                st.rerun()
            else:
                st.error("Authorised NGO or Admin credentials required.")
    ui.render_footer()
    st.stop()

all_requests = db.get_blood_requests()
if not all_requests:
    ui.render_empty_state("No Blood Requests", "No hospital blood requests are available yet.", "bell")
    ui.render_footer()
    st.stop()

req_map = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) — {r['hospital_name']} [{r['status']}]": r for r in all_requests}
selected_req = req_map[st.selectbox("Select Blood Request", list(req_map.keys()))]

allowed, gate_reason = notifications.can_dispatch_alerts(selected_req)
matches = []

if not allowed:
    st.error(f"Alert Dispatch Blocked: {gate_reason}")
    st.info("Authorised NGO human verification is required on **NGO & Admin** before any alerts can be sent.")
else:
    st.success(f"Human Verification Gate Passed — {gate_reason}")

    col_cfg, col_preview = st.columns([1.25, 1.0])
    with col_cfg:
        max_km = st.slider("Match Radius (km)", 10, 500, 150, 10)
        channel = st.selectbox("Channel Mode", notifications.ALERT_CHANNELS)
        lang_override = st.selectbox("Alert Language", ("Donor Preferred Language", *db.SUPPORTED_LANGUAGES))
        lang_val = None if lang_override == "Donor Preferred Language" else lang_override

        donors = db.get_all_donors()
        matches = matching.rank_donors_for_request(
            selected_req, donors, max_distance_km=float(max_km), include_ineligible=False, preferred_channel=channel
        )

        if not matches:
            ui.render_empty_state("No Eligible Donors", "No consented, compatible donors found within this radius.", "users")
        else:
            df_m = pd.DataFrame(matches)[
                ["donor_id", "full_name", "blood_group", "distance_km", "match_score", "alert_preference", "match_explanation"]
            ]
            df_m.columns = ["ID", "Donor", "Blood", "Dist (km)", "Score", "Pref", "Why Matched"]
            st.dataframe(df_m, width="stretch", hide_index=True, height=240)

            donor_choices = {f"{m['full_name']} ({m['blood_group']}, {m['distance_km']} km, Score {m['match_score']})": m for m in matches}
            selected_labels = st.multiselect("Select Opted-In Donors", list(donor_choices.keys()), default=list(donor_choices.keys())[:3])
            chosen_matches = [donor_choices[lbl] for lbl in selected_labels]

            if st.button("Dispatch Simulated Smart Alerts", width="stretch"):
                with st.spinner("Dispatching human-verified alerts..."):
                    ok, msg, _ = notifications.dispatch_verified_alerts(
                        request_row=selected_req,
                        matched_donors=chosen_matches,
                        channel=channel,
                        language_override=lang_val,
                    )
                if ok:
                    st.session_state["flash_success"] = msg
                    st.rerun()
                else:
                    st.warning(msg)

    with col_preview:
        st.markdown("#### Localized Simulated Alert Preview")
        if matches:
            sample_msg = notifications.compose_alert_message(matches[0], selected_req, language=lang_val)
            ui.render_html(
                f"""
                <div class="saas-card">
                    <span class="gold-pill">SIMULATED DEMO ALERT ({channel})</span>
                    <p style="margin-top:0.6rem;color:#101A2C;font-weight:500;">{sample_msg}</p>
                </div>
                """
            )
        else:
            ui.render_empty_state("Preview Unavailable", "Select a verified request with matched donors to preview the alert.", "bell")

st.markdown("---")
st.markdown("#### Notification & Alert History")
notifs = db.get_notifications()
if notifs:
    df_a = pd.DataFrame(notifs)[
        ["id", "request_id", "donor_name", "channel", "match_score", "distance_km", "is_read", "status", "human_verified_by", "created_at"]
    ]
    df_a.columns = ["ID", "Req ID", "Donor", "Channel", "Score", "Dist (km)", "Read", "Status", "NGO Verifier", "Timestamp"]
    st.dataframe(df_a, width="stretch", hide_index=True)
else:
    ui.render_empty_state("No Alerts Sent", "Dispatched smart alerts will be logged here.", "bell")

ui.render_footer()
