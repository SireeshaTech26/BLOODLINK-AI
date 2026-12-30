"""Page 2: Hospital Dashboard, Request Submission, AI Risk & Matching."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import fraud_detection
import matching
import ui_components as ui

ui.init_page("Hospital Dashboard | BloodLink AI", active_nav="Hospital Portal")

ui.render_hero(
    badge="Hospital Operations",
    title="Hospital Coordination Dashboard",
    subtitle="Submit blood requisitions, inspect AI matching explanations, and monitor donor responses.",
    variant="hospital",
)

auth_user = st.session_state.get("auth_user")

if not auth_user or auth_user.get("role") != "hospital":
    st.info("Sign in with an authorised Hospital account (Demo: `deccan.pulse@example.org` / `Hospital@123`).")
    with st.form("hosp_login_form"):
        h_email = st.text_input("Hospital Email", value="deccan.pulse@example.org")
        h_pass = st.text_input("Password", type="password", value="Hospital@123")
        if st.form_submit_button("Sign In as Hospital", width="stretch"):
            with st.spinner("Authenticating hospital..."):
                u = db.authenticate_user(h_email, h_pass, expected_role="hospital")
            if u:
                st.session_state["auth_user"] = u
                st.rerun()
            else:
                st.error("Invalid hospital credentials.")
    ui.render_footer()
    st.stop()

hosp = auth_user["profile"]
hosp_requests = db.get_blood_requests(hospital_id=int(hosp["id"]))
pending_cnt = sum(1 for r in hosp_requests if r["status"] == "Pending NGO Verification")
fulfilled_cnt = sum(1 for r in hosp_requests if r["status"] == "Fulfilled")

s1, s2, s3 = st.columns(3)
with s1:
    ui.render_stat_card("Hospital Facility", hosp["city"], f"{hosp['name']} ({hosp['license_number']})", "hospital")
with s2:
    ui.render_stat_card("Total Requisitions", len(hosp_requests), f"{pending_cnt} pending NGO review", "activity")
with s3:
    ui.render_stat_card("Fulfilled Requests", fulfilled_cnt, "Verified & completed", "award")

ui.render_html("<div style='height:12px;'></div>")

col_form, col_hist = st.columns([1.0, 1.4])

with col_form:
    st.markdown("#### Submit New Blood Request")
    with st.form("hospital_request_form"):
        patient_code = st.text_input("Patient Reference Code (No PII) *", placeholder="PAT-HYD-909")
        blood_group = st.selectbox("Required Blood Group *", db.VALID_BLOOD_GROUPS)
        units_needed = st.number_input("Required Units *", min_value=1, max_value=20, value=2, step=1)
        city_req = st.selectbox("Location City *", sorted(db.CITY_METADATA.keys()), index=sorted(db.CITY_METADATA.keys()).index(hosp["city"]))
        urgency = st.selectbox("Urgency *", db.URGENCY_LEVELS)
        submit_req = st.form_submit_button("Submit Blood Request", width="stretch")

    if submit_req:
        with st.spinner("Running AI duplicate & risk screening..."):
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
            st.session_state["flash_success"] = f"Request #{req_id}: {msg}"
            if risk["risk_score"] >= 30:
                st.session_state["flash_warning"] = f"AI Risk Score: {risk['risk_score']}/100 ({risk['risk_level']}). Flagged for NGO human review."
            st.rerun()
        else:
            st.error(msg)

with col_hist:
    st.markdown("#### Hospital Request History")
    if hosp_requests:
        df = pd.DataFrame(hosp_requests)[
            ["id", "patient_code", "blood_group", "units_needed", "urgency", "status", "ai_risk_score", "ngo_verified_by"]
        ]
        df.columns = ["ID", "Case Code", "Blood", "Units", "Urgency", "Status", "AI Risk", "NGO Verifier"]
        st.dataframe(df, width="stretch", hide_index=True, height=340)
    else:
        ui.render_empty_state("No Requests Yet", "Submit a blood request on the left to begin.", "activity")

st.markdown("---")
col_match, col_resp = st.columns(2)

with col_match:
    st.markdown("#### AI Donor Matching & Explanations")
    if hosp_requests:
        req_opts = {f"#{r['id']} | {r['blood_group']} ({r['urgency']}) [{r['status']}]": r for r in hosp_requests}
        sel_req = req_opts[st.selectbox("Select Request", list(req_opts.keys()))]
        matches = matching.rank_donors_for_request(sel_req, db.get_all_donors(), max_distance_km=200.0)
        if matches:
            df_m = pd.DataFrame(matches)[["full_name", "blood_group", "distance_km", "match_score", "match_explanation"]]
            df_m.columns = ["Donor", "Blood", "Dist (km)", "Score", "Why Matched"]
            st.dataframe(df_m, width="stretch", hide_index=True, height=260)
        else:
            ui.render_empty_state("No Nearby Matches", "No eligible consented donors found within 200 km.", "users")
    else:
        ui.render_empty_state("No Requests Selected", "Create a request to preview AI donor matching.", "users")

with col_resp:
    st.markdown("#### Donor Responses")
    if hosp_requests:
        responses = db.get_donor_responses(request_id=int(sel_req["id"]))
        if responses:
            df_r = pd.DataFrame(responses)[["full_name", "blood_group", "city", "response", "created_at"]]
            df_r.columns = ["Donor", "Blood", "City", "Response", "Responded At"]
            st.dataframe(df_r, width="stretch", hide_index=True, height=260)
        else:
            ui.render_empty_state("Awaiting Responses", "Donor Accept/Decline responses will appear here.", "bell")

ui.render_footer()
