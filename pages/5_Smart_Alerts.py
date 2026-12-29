"""Page 5: Smart Blood Alerts Dispatch Center (Simulated Demo Mode)."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

import database as db
import matching
import notifications

st.set_page_config(page_title="Smart Alerts | BloodLink AI", page_icon="🚨", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero">
        <h1>🚨 Smart Blood Alerts (Simulated Demo Mode)</h1>
        <p>Human-verified, consent-enforced, duplicate-protected donor alerting with AI match explanations.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

all_requests = db.get_blood_requests()
if not all_requests:
    st.info("No blood requests available.")
    st.stop()

req_map = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) — {r['hospital_name']} [{r['status']}]": r for r in all_requests}
selected_req = req_map[st.selectbox("Select Blood Request", list(req_map.keys()))]

allowed, gate_reason = notifications.can_dispatch_alerts(selected_req)

if not allowed:
    st.error(f"🛑 Alert Dispatch Blocked: {gate_reason}")
    st.info("Authorised NGO human verification is mandatory on **3_NGO_Dashboard** before any alerts can be sent.")
else:
    st.success(f"✅ Human Verification Gate Passed — {gate_reason}")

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
            st.warning("No eligible, consented compatible donors found within this radius.")
        else:
            df_m = pd.DataFrame(matches)[
                ["donor_id", "full_name", "blood_group", "distance_km", "match_score", "alert_preference", "match_explanation"]
            ]
            df_m.columns = ["ID", "Donor", "Blood", "Dist (km)", "Score", "Pref", "Why Matched"]
            st.dataframe(df_m, use_container_width=True, hide_index=True, height=240)

            donor_choices = {f"{m['full_name']} ({m['blood_group']}, {m['distance_km']} km, Score {m['match_score']})": m for m in matches}
            selected_labels = st.multiselect("Select Opted-In Donors", list(donor_choices.keys()), default=list(donor_choices.keys())[:3])
            chosen_matches = [donor_choices[lbl] for lbl in selected_labels]

            if st.button("🚀 Dispatch Simulated Smart Alerts", use_container_width=True):
                ok, msg, _ = notifications.dispatch_verified_alerts(
                    request_row=selected_req,
                    matched_donors=chosen_matches,
                    channel=channel,
                    language_override=lang_val,
                )
                if ok:
                    st.success(msg)
                    st.rerun()
                else:
                    st.warning(msg)

    with col_preview:
        st.markdown("#### Localized Simulated Alert Preview")
        if matches:
            sample_msg = notifications.compose_alert_message(matches[0], selected_req, language=lang_val)
            st.markdown(
                f"""
                <div class="glass-card">
                    <div style="font-size:0.78rem;color:#FBBF24;font-weight:700;">SIMULATED DEMO ALERT ({channel})</div>
                    <p style="margin-top:0.5rem;color:#F8FAFC;">{sample_msg}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )

st.markdown("---")
st.markdown("#### 📡 Notification & Alert History")
notifs = db.get_notifications()
if notifs:
    df_a = pd.DataFrame(notifs)[
        ["id", "request_id", "donor_name", "channel", "match_score", "distance_km", "is_read", "status", "human_verified_by", "created_at"]
    ]
    df_a.columns = ["ID", "Req ID", "Donor", "Channel", "Score", "Dist (km)", "Read", "Status", "NGO Verifier", "Timestamp"]
    st.dataframe(df_a, use_container_width=True, hide_index=True)
