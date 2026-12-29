"""Page 4: Donor Dashboard, Profile Editing, Smart Notifications & Voice Readout."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

import database as db
import matching
import voice_assistant

st.set_page_config(page_title="Donor Dashboard | BloodLink AI", page_icon="❤️", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero hero-donor">
        <h1>❤️ Donor Dashboard & Notifications</h1>
        <p>Manage your profile, alert consent, unread notifications, and LIFE AI voice readout.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

donor_id = st.session_state.get("donor_id")
all_donors = db.get_all_donors()

if not donor_id:
    st.warning("Sign in on **1_Donor_Registration** or load a fictional demo donor session below:")
    demo_map = {f"{d['full_name']} ({d['blood_group']} • {d['city']})": d["id"] for d in all_donors}
    chosen = st.selectbox("Demo Donor Account", list(demo_map.keys()))
    if st.button("Load Demo Donor Session"):
        st.session_state["donor_id"] = demo_map[chosen]
        st.rerun()
    st.stop()

donor = db.get_donor_by_id(donor_id)
if not donor:
    st.error("Donor record not found.")
    st.stop()

eligible, elig_msg = matching.check_eligibility(donor)
all_notifs = db.get_notifications(donor_id=donor["id"])
unread_notifs = [n for n in all_notifs if not n["is_read"]]

c1, c2, c3, c4 = st.columns(4)
with c1:
    st.markdown(f"<div class='metric-card'><div class='metric-label'>Blood Group</div><div class='metric-value'>{donor['blood_group']}</div><div class='metric-sub'>{donor['city']}, {donor['state']}</div></div>", unsafe_allow_html=True)
with c2:
    st.markdown(f"<div class='metric-card'><div class='metric-label'>Unread Alerts</div><div class='metric-value'>{len(unread_notifs)}</div><div class='metric-sub'>Total alerts: {len(all_notifs)}</div></div>", unsafe_allow_html=True)
with c3:
    st.markdown(f"<div class='metric-card'><div class='metric-label'>Impact Points</div><div class='metric-value'>{donor['points']}</div><div class='metric-sub'>{donor['badge_tier']}</div></div>", unsafe_allow_html=True)
with c4:
    st.markdown(f"<div class='metric-card'><div class='metric-label'>Operational Status</div><div class='metric-value' style='font-size:1.25rem;'>{'Ready' if eligible else 'Paused'}</div><div class='metric-sub'>{elig_msg}</div></div>", unsafe_allow_html=True)

st.markdown("<br>", unsafe_allow_html=True)

# LIFE AI Notification Voice Integration
latest_msg = all_notifs[0]["message"] if all_notifs else ""
unread_combined = " ... ".join(n["message"] for n in unread_notifs) if unread_notifs else ""
voice_lang = st.selectbox(
    "LIFE AI Notification Voice Language",
    db.SUPPORTED_LANGUAGES,
    index=db.SUPPORTED_LANGUAGES.index(donor["preferred_language"]) if donor["preferred_language"] in db.SUPPORTED_LANGUAGES else 0,
)
voice_assistant.render_voice_widget(
    language=voice_lang,
    text_to_speak=latest_msg,
    latest_notification_text=latest_msg,
    all_unread_text=unread_combined,
    show_mic=False,
)

col_prof, col_notifs = st.columns([0.95, 1.45])

with col_prof:
    st.markdown("#### Edit Donor Profile & Consent")
    with st.form("donor_profile_edit_form"):
        phone_val = st.text_input("Mobile Number", value=donor["phone"])
        city_val = st.selectbox("City", sorted(db.CITY_METADATA.keys()), index=sorted(db.CITY_METADATA.keys()).index(donor["city"]))
        avail_val = st.checkbox("Available for donation", value=bool(donor["is_available"]))
        consent_val = st.checkbox("Consent to receive verified blood alerts", value=bool(donor.get("alert_consent", 1)))
        pref_ch = st.selectbox("Alert Preference", db.ALERT_PREFERENCES, index=db.ALERT_PREFERENCES.index(donor.get("alert_preference", "In-App")))
        pref_lang = st.selectbox("Preferred Language", db.SUPPORTED_LANGUAGES, index=db.SUPPORTED_LANGUAGES.index(donor["preferred_language"]))
        if st.form_submit_button("Save Profile Changes", use_container_width=True):
            ok, msg = db.update_donor_profile(donor["id"], phone_val, city_val, avail_val, consent_val, pref_ch, pref_lang)
            if ok:
                st.success(msg)
                st.rerun()
            else:
                st.error(msg)

with col_notifs:
    h_col1, h_col2 = st.columns([2, 1])
    h_col1.markdown(f"#### 🔔 Notifications & Alert History")
    if unread_notifs and h_col2.button("Mark All Read", use_container_width=True):
        db.mark_all_notifications_read(donor["id"])
        st.rerun()

    if not all_notifs:
        st.info("No simulated notifications assigned to you yet.")
    else:
        for n in all_notifs:
            unread_badge = "<span class='notif-glow-badge'>NEW UNREAD</span> " if not n["is_read"] else ""
            st.markdown(
                f"""
                <div class="glass-card">
                    {unread_badge}<strong>Alert #{n['id']}</strong> • {n['channel']} •
                    Match: <b>{n['match_score']}%</b> ({n['distance_km']} km)<br>
                    <p style="color:#F8FAFC;margin:0.45rem 0;">{n['message']}</p>
                    <span style="color:#94A3B8;font-size:0.8rem;">
                        Why matched: {n['match_explanation']}<br>
                        Status: <b>{n['status']}</b> • Verified by: {n['human_verified_by']} • {n['created_at']}
                    </span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            b1, b2, b3 = st.columns([1, 1, 1])
            if n["status"] == "Sent":
                if b1.button("✅ Accept", key=f"acc_{n['id']}"):
                    db.respond_to_notification(n["id"], "Accepted")
                    st.rerun()
                if b2.button("❌ Decline", key=f"dec_{n['id']}"):
                    db.respond_to_notification(n["id"], "Declined")
                    st.rerun()
            if not n["is_read"]:
                if b3.button("👁️ Mark Read", key=f"read_{n['id']}"):
                    db.mark_notification_read(n["id"])
                    st.rerun()
