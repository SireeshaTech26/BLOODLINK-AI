"""Low-Network Mode, Non-Sensitive Caching, and Offline Sync Queue for BloodLink AI."""

from __future__ import annotations

import json
import uuid
from typing import Any

import streamlit as st

import database as db
import fraud_detection


def get_safe_cached_summary() -> dict[str, Any]:
    """
    Return non-sensitive aggregate platform data safe for lightweight/offline caching.
    Never includes donor passwords, emails, or phone numbers.
    """
    metrics = db.get_dashboard_metrics()
    hospitals = [
        {"id": h["id"], "name": h["name"], "city": h["city"], "state": h["state"]}
        for h in db.get_all_hospitals()
    ]
    open_requests = [
        {
            "id": r["id"],
            "hospital_name": r["hospital_name"],
            "blood_group": r["blood_group"],
            "units_needed": r["units_needed"],
            "urgency": r["urgency"],
            "city": r["city"],
            "status": r["status"],
        }
        for r in db.get_blood_requests()
        if r["status"] not in ("Fulfilled", "Rejected")
    ]
    return {
        "metrics": metrics,
        "hospitals": hospitals,
        "open_requests": open_requests,
        "cached_at": db.utc_now_iso(),
    }


def save_request_draft_offline(
    hospital_id: int,
    patient_code: str,
    blood_group: str,
    units_needed: int,
    urgency: str,
    city: str,
) -> tuple[bool, str, str]:
    """Queue a blood request draft locally without marking it submitted or verified."""
    draft_id = f"DRAFT-{uuid.uuid4().hex[:10].upper()}"
    payload = {
        "hospital_id": int(hospital_id),
        "patient_code": (patient_code or "").strip(),
        "blood_group": blood_group,
        "units_needed": int(units_needed),
        "urgency": urgency,
        "city": city,
    }
    ok, msg = db.enqueue_offline_draft(draft_id, "blood_request", payload)
    return ok, msg, draft_id


def sync_offline_queue() -> dict[str, Any]:
    """
    Attempt to sync all Pending Sync or Failed drafts to SQLite when online.
    Prevents duplicate submissions via unique client_draft_id.
    """
    queue = db.get_offline_queue()
    pending = [q for q in queue if q["sync_status"] in ("Pending Sync", "Failed")]
    synced_count = 0
    failed_count = 0
    messages: list[str] = []

    hospitals = {h["id"]: h for h in db.get_all_hospitals()}
    existing_requests = db.get_blood_requests()

    for item in pending:
        try:
            payload = json.loads(item["payload_json"])
            hosp_id = int(payload["hospital_id"])
            hosp = hospitals.get(hosp_id)
            if not hosp:
                raise ValueError(f"Hospital ID {hosp_id} not found.")

            risk = fraud_detection.analyze_request_risk(
                hospital_row=hosp,
                patient_code=payload["patient_code"],
                blood_group=payload["blood_group"],
                units_needed=int(payload["units_needed"]),
                urgency=payload["urgency"],
                city=payload.get("city", hosp["city"]),
                existing_requests=existing_requests,
            )
            ok, msg, req_id = db.create_blood_request(
                hospital_id=hosp_id,
                patient_code=payload["patient_code"],
                blood_group=payload["blood_group"],
                units_needed=int(payload["units_needed"]),
                urgency=payload["urgency"],
                city_override=payload.get("city"),
                ai_risk_score=risk["risk_score"],
                ai_indicators=risk["indicators"],
                duplicates=risk["possible_duplicates"],
                client_draft_id=item["client_draft_id"],
            )
            if ok:
                db.update_offline_queue_item(item["id"], "Synced")
                synced_count += 1
                messages.append(f"Synced {item['client_draft_id']} -> Request #{req_id} (Pending NGO Verification)")
                existing_requests = db.get_blood_requests()
            else:
                db.update_offline_queue_item(item["id"], "Failed", msg)
                failed_count += 1
                messages.append(f"Failed {item['client_draft_id']}: {msg}")
        except Exception as exc:
            db.update_offline_queue_item(item["id"], "Failed", str(exc))
            failed_count += 1
            messages.append(f"Error {item['client_draft_id']}: {exc}")

    return {
        "synced": synced_count,
        "failed": failed_count,
        "messages": messages,
        "last_sync_at": db.utc_now_iso() if synced_count > 0 else None,
    }


def render_indexeddb_sync_widget(cached_summary: dict[str, Any], pending_drafts: list[dict[str, Any]]) -> None:
    """Persist non-sensitive summary and offline draft metadata in browser IndexedDB."""
    safe_summary_json = json.dumps(cached_summary)
    safe_drafts_json = json.dumps(
        [
            {
                "client_draft_id": d["client_draft_id"],
                "sync_status": d["sync_status"],
                "created_at": d["created_at"],
            }
            for d in pending_drafts
        ]
    )

    html_code = f"""
    <div style="
        background: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #D4AF37;
        border-radius: 12px;
        padding: 12px 16px;
        color: #101A2C;
        font-family: Inter, system-ui, sans-serif;
        font-size: 13px;
        box-shadow: 0 2px 8px rgba(16, 26, 44, 0.05);
    ">
        <div style="display:flex; justify-content:space-between; align-items:center;">
            <span><strong style="color:#101A2C;">IndexedDB Offline Cache</strong> • Non-sensitive summary & draft IDs</span>
            <span id="idb-status" style="color:#15803D;font-weight:600;">Initializing...</span>
        </div>
    </div>
    <script>
        const summaryData = {safe_summary_json};
        const draftsData = {safe_drafts_json};
        const req = indexedDB.open("BloodLinkOfflineDB", 1);
        req.onupgradeneeded = (e) => {{
            const db = e.target.result;
            if (!db.objectStoreNames.contains("cache")) db.createObjectStore("cache", {{ keyPath: "key" }});
            if (!db.objectStoreNames.contains("drafts")) db.createObjectStore("drafts", {{ keyPath: "client_draft_id" }});
        }};
        req.onsuccess = (e) => {{
            const db = e.target.result;
            const tx = db.transaction(["cache", "drafts"], "readwrite");
            tx.objectStore("cache").put({{ key: "safe_summary", data: summaryData }});
            draftsData.forEach(d => tx.objectStore("drafts").put(d));
            tx.oncomplete = () => {{
                document.getElementById("idb-status").innerText = "Cached (" + draftsData.length + " draft(s) tracked)";
            }};
        }};
        req.onerror = () => {{
            document.getElementById("idb-status").innerText = "IndexedDB unavailable in this browser";
        }};
    </script>
    """
    st.iframe(html_code, height=62)
