"""Smart Blood Alerts & Human-Verified Notification Engine for BloodLink AI."""

from __future__ import annotations

from typing import Any

import database as db

ALERT_CHANNELS = ("Donor Preferred", "In-App", "WhatsApp", "SMS", "Voice")

LOCALIZED_ALERT_TEMPLATES: dict[str, str] = {
    "English": (
        "[BloodLink AI DEMO] {urgency} {blood_group} blood needed at {hospital_name}, {city} "
        "({distance_km} km away). Units: {units}. Verified by {verifier}. Reply ACCEPT to confirm."
    ),
    "Hindi": (
        "[BloodLink AI DEMO] {city} के {hospital_name} में {urgency} {blood_group} रक्त की आवश्यकता है "
        "({distance_km} किमी दूर)। यूनिट: {units}। सत्यापित: {verifier}। ACCEPT लिखें।"
    ),
    "Telugu": (
        "[BloodLink AI DEMO] {city} లోని {hospital_name} వద్ద {urgency} {blood_group} రక్తం అవసరం "
        "({distance_km} కి.మీ దూరం). యూనిట్లు: {units}. ధృవీకరణ: {verifier}. ACCEPT పంపండి."
    ),
    "Tamil": (
        "[BloodLink AI DEMO] {city} {hospital_name} மருத்துவமனையில் {urgency} {blood_group} இரத்தம் தேவை "
        "({distance_km} கி.மீ). அலகுகள்: {units}. சரிபார்ப்பு: {verifier}. ACCEPT என பதிலளிக்கவும்."
    ),
    "Kannada": (
        "[BloodLink AI DEMO] {city} ನ {hospital_name} ಆಸ್ಪತ್ರೆಯಲ್ಲಿ {urgency} {blood_group} ರಕ್ತದ ಅಗತ್ಯವಿದೆ "
        "({distance_km} ಕಿ.ಮೀ). ಯೂನಿಟ್‌ಗಳು: {units}. ಪರಿಶೀಲನೆ: {verifier}. ACCEPT ಉತ್ತರಿಸಿ."
    ),
}


def can_dispatch_alerts(request_row: dict[str, Any] | None) -> tuple[bool, str]:
    """Enforce mandatory human NGO verification before any donor alerts are dispatched."""
    if not request_row:
        return False, "Blood request not found."
    status = request_row.get("status", "")
    verifier = (request_row.get("ngo_verified_by") or "").strip()
    if status not in ("Verified - Ready for Alerts", "Alerts Dispatched"):
        return False, f"Human NGO verification required first. Current status: '{status}'."
    if not verifier:
        return False, "Missing authorised NGO verifier identity on this request."
    return True, f"Verified by {verifier}"


def compose_alert_message(
    donor_match: dict[str, Any],
    request_row: dict[str, Any],
    language: str | None = None,
) -> str:
    lang = language or donor_match.get("preferred_language") or "English"
    template = LOCALIZED_ALERT_TEMPLATES.get(lang, LOCALIZED_ALERT_TEMPLATES["English"])
    return template.format(
        urgency=request_row["urgency"].upper(),
        blood_group=request_row["blood_group"],
        hospital_name=request_row["hospital_name"],
        city=request_row["city"],
        distance_km=donor_match["distance_km"],
        units=request_row["units_needed"],
        verifier=request_row.get("ngo_verified_by") or "NGO Officer",
    )


def dispatch_verified_alerts(
    request_row: dict[str, Any],
    matched_donors: list[dict[str, Any]],
    channel: str = "Donor Preferred",
    language_override: str | None = None,
) -> tuple[bool, str, list[int]]:
    """
    Verify NGO approval, enforce donor consent, prevent duplicate alerts,
    and dispatch simulated in-app alerts.
    """
    allowed, reason = can_dispatch_alerts(request_row)
    if not allowed:
        return False, reason, []

    if channel not in ALERT_CHANNELS:
        return False, f"Unsupported alert channel '{channel}'.", []

    if not matched_donors:
        return False, "No donors selected for alert dispatch.", []

    verifier = request_row["ngo_verified_by"]
    created_ids: list[int] = []
    skipped_dups = 0
    skipped_consent = 0

    for donor in matched_donors:
        if not donor.get("alert_consent", True):
            skipped_consent += 1
            continue

        effective_channel = donor.get("alert_preference", "In-App") if channel == "Donor Preferred" else channel
        msg = compose_alert_message(donor, request_row, language=language_override)
        created, notif_id = db.create_notification(
            request_id=int(request_row["id"]),
            donor_id=int(donor["donor_id"]),
            donor_name=donor["full_name"],
            donor_phone=donor["phone"],
            channel=effective_channel,
            match_score=float(donor["match_score"]),
            match_explanation=donor.get("match_explanation", "Compatible donor"),
            distance_km=float(donor["distance_km"]),
            message=msg,
            human_verified_by=verifier,
        )
        if created and notif_id:
            created_ids.append(notif_id)
        else:
            skipped_dups += 1

    summary_parts = [f"Dispatched {len(created_ids)} simulated alert(s) for Request #{request_row['id']}."]
    if skipped_dups:
        summary_parts.append(f"Prevented {skipped_dups} duplicate alert(s).")
    if skipped_consent:
        summary_parts.append(f"Skipped {skipped_consent} donor(s) without alert consent.")
    return len(created_ids) > 0, " ".join(summary_parts), created_ids
