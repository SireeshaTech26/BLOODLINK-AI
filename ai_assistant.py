"""LIFE AI — Your BloodLink Assistant (Multilingual + Non-Diagnostic Guardrails)."""

from __future__ import annotations

import os
import re
from typing import Any

from dotenv import load_dotenv

import database as db
from matching import BLOOD_COMPATIBILITY

load_dotenv()

GREETINGS: dict[str, str] = {
    "English": "Hello! I am LIFE AI — Your BloodLink Assistant. I can help you navigate the platform, check request statuses, register as a donor, and read your alerts aloud.",
    "Hindi": "नमस्ते! मैं LIFE AI हूँ — आपका BloodLink सहायक। मैं आपको प्लेटफॉर्म नेविगेट करने, अनुरोध स्थिति देखने, दाता के रूप में पंजीकरण करने और अलर्ट पढ़ने में मदद कर सकता हूँ।",
    "Tamil": "வணக்கம்! நான் LIFE AI — உங்கள் BloodLink உதவியாளர். தளத்தை பயன்படுத்த, கோரிக்கை நிலையை பார்க்க, மற்றும் எச்சரிக்கைகளை வாசிக்க நான் உதவுவேன்.",
    "Telugu": "నమస్కారం! నేను LIFE AI — మీ BloodLink సహాయకుడిని. ప్లాట్‌ఫారమ్ నావిగేట్ చేయడానికి, అభ్యర్థన స్థితిని చూడటానికి మరియు అలర్ట్‌లను చదవడానికి నేను సహాయపడతాను.",
    "Kannada": "ನಮಸ್ಕಾರ! ನಾನು LIFE AI — ನಿಮ್ಮ BloodLink ಸಹಾಯಕ. ಪ್ಲಾಟ್‌ಫಾರ್ಮ್ ಬಳಸಲು, ವಿನಂತಿ ಸ್ಥಿತಿಯನ್ನು ನೋಡಲು ಮತ್ತು ಎಚ್ಚರಿಕೆಗಳನ್ನು ಓದಲು ನಾನು ಸಹಾಯ ಮಾಡುತ್ತೇನೆ.",
}

SAFETY_DISCLAIMER: dict[str, str] = {
    "English": "Note: LIFE AI does not provide medical diagnosis or make clinical eligibility decisions. Please consult a qualified clinician or blood bank medical officer for clinical screening.",
    "Hindi": "नोट: LIFE AI चिकित्सा निदान या नैदानिक पात्रता निर्णय नहीं देता है। कृपया चिकित्सकीय जांच के लिए डॉक्टर या ब्लड बैंक अधिकारी से परामर्श लें।",
    "Tamil": "குறிப்பு: LIFE AI மருத்துவ நோயறிதல் அல்லது மருத்துவ தகுதி முடிவுகளை வழங்காது. மருத்துவ பரிசோதனைக்கு மருத்துவரை அணுகவும்.",
    "Telugu": "గమనిక: LIFE AI వైద్య నిర్ధారణ లేదా క్లినికల్ అర్హత నిర్ణయాలు తీసుకోదు. దయచేసి వైద్యుడిని సంప్రదించండి.",
    "Kannada": "ಸೂಚನೆ: LIFE AI ವೈದ್ಯಕೀಯ ರೋಗನಿರ್ಣಯ ಅಥವಾ ಕ್ಲಿನಿಕಲ್ ಅರ್ಹತಾ ನಿರ್ಧಾರಗಳನ್ನು ನೀಡುವುದಿಲ್ಲ. ದಯವಿಟ್ಟು ವೈದ್ಯರನ್ನು ಸಂಪರ್ಕಿಸಿ.",
}

STATUS_TEMPLATE: dict[str, str] = {
    "English": "Live BloodLink Status: {total_donors} donors ({available_donors} available & consented), {active_requests} active requests, {pending_verifications} awaiting NGO human review, and {alerts_sent} simulated alerts sent.",
    "Hindi": "लाइव BloodLink स्थिति: {total_donors} दाता ({available_donors} उपलब्ध), {active_requests} सक्रिय अनुरोध, {pending_verifications} NGO समीक्षा में, और {alerts_sent} अलर्ट भेजे गए।",
    "Tamil": "நேரலை BloodLink நிலை: {total_donors} தானம் செய்பவர்கள் ({available_donors} தயார்), {active_requests} கோரிக்கைகள், {pending_verifications} NGO சரிபார்ப்பில், {alerts_sent} எச்சரிக்கைகள்.",
    "Telugu": "లైవ్ BloodLink స్థితి: {total_donors} దాతలు ({available_donors} అందుబాటులో), {active_requests} అభ్యర్థనలు, {pending_verifications} NGO పరిశీలనలో, {alerts_sent} అలర్ట్‌లు.",
    "Kannada": "ಲೈವ್ BloodLink ಸ್ಥಿತಿ: {total_donors} ದಾನಿಗಳು ({available_donors} ಲಭ್ಯ), {active_requests} ವಿನಂತಿಗಳು, {pending_verifications} NGO ಪರಿಶೀಲನೆಯಲ್ಲಿವೆ, {alerts_sent} ಎಚ್ಚರಿಕೆಗಳು.",
}


def _detect_blood_group(text: str) -> str | None:
    match = re.search(r"\b(AB|A|B|O)\s*([+-])\b", text.upper())
    return f"{match.group(1)}{match.group(2)}" if match else None


def _detect_intent(query: str) -> str:
    q = query.lower()
    if any(w in q for w in ("diagnos", "symptom", "disease", "medicine", "anemia", "safe for me", "am i medically", "clinical")):
        return "medical_guardrail"
    if any(w in q for w in ("register", "sign up", "join", "how to become", "पंजीकरण", "నమోదు", "பதிவு", "ನೋಂದಣಿ")):
        return "registration_help"
    if any(w in q for w in ("alert", "notification", "ngo", "verify", "how do alerts", "अलर्ट", "అలర్ట్", "எச்சரிக்கை", "ಎಚ್ಚರಿಕೆ")):
        return "alert_workflow"
    if any(w in q for w in ("compat", "receive", "donate to", "blood group", "match")) or _detect_blood_group(query):
        return "compatibility"
    if any(w in q for w in ("status", "how many", "active", "request", "स्थिति", "స్థితి", "நிலை", "ಸ್ಥಿತಿ")):
        return "live_status"
    return "navigation"


def _offline_reply(query: str, language: str, metrics: dict[str, int]) -> tuple[str, str]:
    intent = _detect_intent(query)
    lang = language if language in GREETINGS else "English"

    if intent == "medical_guardrail":
        return (
            f"{SAFETY_DISCLAIMER[lang]}\n\n"
            "I can still help you navigate BloodLink AI, check request statuses, or explain how NGO-verified alerts work."
        ), intent

    if intent == "registration_help":
        return (
            f"{GREETINGS[lang]}\n\n"
            "To register as a donor: open **1_Donor_Registration** in the sidebar, enter your name, email, mobile, "
            "password, blood group, age (18+), city/district/state, availability, and alert consent."
        ), intent

    if intent == "alert_workflow":
        return (
            f"{GREETINGS[lang]}\n\n"
            "How Smart Blood Alerts work:\n"
            "1. Hospital submits a request.\n"
            "2. AI checks duplicate & risk indicators.\n"
            "3. Authorised NGO human officer verifies & approves.\n"
            "4. Matched, opted-in donors receive in-app simulated alerts and can Accept or Decline."
        ), intent

    if intent == "compatibility":
        bg = _detect_blood_group(query)
        if bg and bg in BLOOD_COMPATIBILITY:
            donors_str = ", ".join(BLOOD_COMPATIBILITY[bg])
            return f"General ABO/Rh reference for {bg} recipients: compatible donor groups are {donors_str}.\n\n{SAFETY_DISCLAIMER[lang]}", intent
        summary = " | ".join(f"{k} <- ({', '.join(v)})" for k, v in BLOOD_COMPATIBILITY.items())
        return f"Blood group reference: {summary}\n\n{SAFETY_DISCLAIMER[lang]}", intent

    if intent == "live_status":
        return STATUS_TEMPLATE[lang].format(**metrics), intent

    return f"{GREETINGS[lang]}\n\n{STATUS_TEMPLATE[lang].format(**metrics)}", intent


def ask_life_ai(query: str, language: str = "English", session_id: str = "default") -> dict[str, Any]:
    cleaned_query = (query or "").strip()
    if not cleaned_query:
        return {"reply": GREETINGS.get(language, GREETINGS["English"]), "intent": "greeting", "language": language, "used_llm": False}

    metrics = db.get_dashboard_metrics()
    intent = _detect_intent(cleaned_query)

    # Always enforce non-diagnostic guardrail locally first
    if intent == "medical_guardrail":
        reply_text, intent = _offline_reply(cleaned_query, language, metrics)
        db.log_ai_interaction(session_id, language, cleaned_query, reply_text, intent)
        return {"reply": reply_text, "intent": intent, "language": language, "used_llm": False}

    api_key = (os.getenv("GEMINI_API_KEY") or "").strip()
    if api_key:
        try:
            from google import genai

            client = genai.Client(api_key=api_key)
            system_prompt = (
                f"You are LIFE AI — Your BloodLink Assistant. Respond strictly in {language}. "
                f"Help users navigate BloodLink AI, understand request statuses, register as donors, and understand alerts. "
                f"NEVER provide medical diagnosis or make clinical eligibility decisions. "
                f"Live metrics: {metrics}."
            )
            response = client.models.generate_content(
                model="gemini-2.5-flash",
                contents=f"{system_prompt}\n\nUser: {cleaned_query}",
            )
            reply_text = (response.text or "").strip()
            if reply_text:
                db.log_ai_interaction(session_id, language, cleaned_query, reply_text, intent)
                return {"reply": reply_text, "intent": intent, "language": language, "used_llm": True}
        except Exception:
            pass

    reply_text, intent = _offline_reply(cleaned_query, language, metrics)
    db.log_ai_interaction(session_id, language, cleaned_query, reply_text, intent)
    return {"reply": reply_text, "intent": intent, "language": language, "used_llm": False}
