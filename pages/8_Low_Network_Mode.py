"""Page 8: Low-Network Mode, Non-Sensitive Cache & Offline Sync Queue."""

from __future__ import annotations

import pandas as pd
import streamlit as st

import database as db
import offline_sync
import ui_components as ui

ui.init_page("Low Network Mode | BloodLink AI", active_nav="Low-Network Mode")

ui.render_hero(
    badge="Offline Resilience",
    title="Low-Network Mode & Offline Sync",
    subtitle="Lightweight view, non-sensitive IndexedDB caching, and duplicate-safe offline request drafting.",
)

if "network_online" not in st.session_state:
    st.session_state["network_online"] = True
if "last_sync_time" not in st.session_state:
    st.session_state["last_sync_time"] = "Not synced in this session yet"

col_net, col_sync = st.columns([1.2, 1.0])
with col_net:
    is_online = st.toggle("Simulate Network Connection (Online / Offline)", value=st.session_state["network_online"])
    st.session_state["network_online"] = is_online
    if is_online:
        st.success("Status: ONLINE — Ready to sync queued drafts.")
    else:
        st.warning("Status: OFFLINE (Low-Network Mode) — Drafts will be queued locally as Pending Sync.")

with col_sync:
    st.info(f"Last Successful Sync: {st.session_state['last_sync_time']}")
    if st.button("Sync Queued Updates Now", disabled=not is_online, width="stretch"):
        with st.spinner("Synchronizing offline drafts..."):
            res = offline_sync.sync_offline_queue()
        if res["last_sync_at"]:
            st.session_state["last_sync_time"] = res["last_sync_at"]
        if res["synced"] > 0:
            st.success(f"Synced {res['synced']} draft(s) -> now Pending NGO Verification.")
        if res["failed"] > 0:
            st.error(f"{res['failed']} draft(s) failed sync. Use Retry once resolved.")
        for m in res["messages"]:
            st.caption(m)

cached = offline_sync.get_safe_cached_summary()
queue = db.get_offline_queue()
offline_sync.render_indexeddb_sync_widget(cached, queue)

col_draft, col_cache = st.columns([1.0, 1.2])

with col_draft:
    st.markdown("#### Save Blood Request Draft Offline")
    st.caption("Drafts saved offline are NEVER marked as submitted or verified until synced and reviewed by an NGO.")
    hosp_map = {f"{h['name']} ({h['city']})": h["id"] for h in cached["hospitals"]}
    with st.form("offline_draft_form"):
        sel_h = st.selectbox("Hospital", list(hosp_map.keys()))
        p_code = st.text_input("Patient Case Code", placeholder="PAT-OFFLINE-101")
        bg = st.selectbox("Blood Group", db.VALID_BLOOD_GROUPS)
        units = st.number_input("Units", min_value=1, max_value=20, value=1)
        urg = st.selectbox("Urgency", db.URGENCY_LEVELS)
        city = st.selectbox("City", sorted(db.CITY_METADATA.keys()))
        if st.form_submit_button("Save Draft to Offline Queue", width="stretch"):
            ok, msg, _ = offline_sync.save_request_draft_offline(
                hospital_id=hosp_map[sel_h],
                patient_code=p_code,
                blood_group=bg,
                units_needed=int(units),
                urgency=urg,
                city=city,
            )
            if ok:
                st.warning(msg)
                st.rerun()
            else:
                st.error(msg)

with col_cache:
    st.markdown("#### Lightweight Cached Summary (Non-Sensitive)")
    st.caption(f"Cached at {cached['cached_at']} — No passwords or private donor PII cached.")
    if cached["open_requests"]:
        st.dataframe(pd.DataFrame(cached["open_requests"]), width="stretch", hide_index=True, height=220)
    else:
        ui.render_empty_state("Cache Empty", "No open requests in lightweight cache.", "wifi")

st.markdown("#### Offline Sync Queue")
if queue:
    df_q = pd.DataFrame(queue)[["id", "client_draft_id", "entity_type", "sync_status", "retry_count", "last_error", "created_at", "synced_at"]]
    st.dataframe(df_q, width="stretch", hide_index=True)
else:
    ui.render_empty_state("Queue Empty", "Saved offline drafts will appear here with Pending Sync status.", "wifi")

ui.render_footer()
