"""Page 2: Hospital Dashboard, Request Submission, AI Risk & Matching."""

from __future__ import annotations

from pathlib import Path
import pandas as pd
import streamlit as st

import database as db
import fraud_detection
import matching

st.set_page_config(page_title="Hospital Dashboard | BloodLink AI", page_icon="🏥", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero hero-hospital">
        <h1>🏥 Hospital Coordination Dashboard</h1>
        <p>Submit blood requests, inspect AI matching & risk indicators, and track donor responses.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

hospitals = db.get_all_hospitals()
auth_user = st.session_state.get("auth_user")

# Role protection / Hospital Sign-in
if not auth_user or auth_user.get("role") != "hospital":
    st.info("Sign in with a Hospital account (Demo: `deccan.pulse@example.org` / `Hospital@123`).")
    c_login, c_demo = st.columns([1.2, 1.0])
    with c_login:
        with st.form("hosp_login_form"):
            h_email = st.text_input("Hospital Email", value="deccan.pulse@example.org")
            h_pass = st.text_input("Password", type="password", value="Hospital@123")
            if st.form_submit_button("Sign In as Hospital", use_container_width=True):
                u = db.authenticate_user(h_email, h_pass, expected_role="hospital")
                if u:
                    st.session_state["auth_user"] = u
                    st.rerun()
                else:
                    st.error("Invalid hospital credentials.")
    st.stop()

hosp = auth_user["profile"]
st.success(f"Authenticated Hospital: **{hosp['name']}** ({hosp['city']}, {hosp['state']}) • License: `{hosp['license_number']}`")

col_form, col_hist = st.columns([1.0, 1.4])

with col_form:
    st.markdown("#### Submit New Blood Request")
    with st.form("hospital_request_form"):
        patient_code = st.text_input("Patient Reference Code (No PII) *", placeholder="PAT-HYD-909")
        blood_group = st.selectbox("Required Blood Group *", db.VALID_BLOOD_GROUPS)
        units_needed = st.number_input("Required Units *", min_value=1, max_value=20, value=2, step=1)
        city_req = st.selectbox("Location City *", sorted(db.CITY_METADATA.keys()), index=sorted(db.CITY_METADATA.keys()).index(hosp["city"]))
        urgency = st.selectbox("Urgency *", db.URGENCY_LEVELS)
        submit_req = st.form_submit_button("Submit Blood Request", use_container_width=True)

    if submit_req:
        existing = db.get_blood_requests()
        risk = fraud_detection.analyze_request_risk(
            hospital_row=hosp,
            patient_code=patient_code,
            blood_group=blood_group,
            units_needed=int(units_needed),
            urgency=urgency,
            city=city_req,
            existing_requests=existing,
        )
        ok, msg, req_id = db.create_blood_request(
            hospital_id=int(hosp["id"]),
            patient_code=patient_code,
            blood_group=blood_group,
            units_needed=int(units_needed),
            urgency=urgency,
            city_override=city_req,
            ai_risk_score=risk["risk_score"],
            ai_indicators=risk["indicators"],
            duplicates=risk["possible_duplicates"],
        )
        if ok:
            st.success(f"Request #{req_id}: {msg}")
            if risk["risk_score"] >= 30:
                st.warning(f"AI Risk Score: {risk['risk_score']}/100 ({risk['risk_level']}). Flagged for human NGO review.")
        else:
            st.error(msg)

with col_hist:
    st.markdown("#### Hospital Request History")
    hosp_requests = db.get_blood_requests(hospital_id=int(hosp["id"]))
    if hosp_requests:
        df = pd.DataFrame(hosp_requests)[
            ["id", "patient_code", "blood_group", "units_needed", "urgency", "status", "ai_risk_score", "ngo_verified_by"]
        ]
        df.columns = ["ID", "Case Code", "Blood", "Units", "Urgency", "Status", "AI Risk", "NGO Verifier"]
        st.dataframe(df, use_container_width=True, hide_index=True, height=340)
    else:
        st.info("No requests submitted by this hospital yet.")

st.markdown("---")
col_match, col_resp = st.columns(2)

with col_match:
    st.markdown("#### 🤖 AI Donor Matching & Explanations")
    if hosp_requests:
        req_opts = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) [{r['status']}]": r for r in hosp_requests}
        sel_req = req_opts[st.selectbox("Select Request", list(req_opts.keys()))]
        matches = matching.rank_donors_for_request(sel_req, db.get_all_donors(), max_distance_km=200.0)
        if matches:
            df_m = pd.DataFrame(matches)[["full_name", "blood_group", "distance_km", "match_score", "match_explanation"]]
            df_m.columns = ["Donor", "Blood", "Dist (km)", "Score", "Why Matched"]
            st.dataframe(df_m, use_container_width=True, hide_index=True, height=260)
        else:
            st.warning("No eligible consented donors within 200 km.")

with col_resp:
    st.markdown("#### 📩 Donor Responses")
    if hosp_requests:
        responses = db.get_donor_responses(request_id=int(sel_req["id"]))
        if responses:
            df_r = pd.DataFrame(responses)[["full_name", "blood_group", "city", "response", "created_at"]]
            df_r.columns = ["Donor", "Blood", "City", "Response", "Responded At"]
            st.dataframe(df_r, use_container_width=True, hide_index=True, height=260)
        else:
            st.info("No donor responses recorded for this request yet.")
