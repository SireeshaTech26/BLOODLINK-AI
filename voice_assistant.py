"""Multilingual Voice Assistant & Notification Voice Reader for LIFE AI."""

from __future__ import annotations

import html
import json
from typing import Any
import streamlit.components.v1 as components

LANGUAGE_CONFIG: dict[str, dict[str, Any]] = {
    "English": {
        "bcp47": "en-IN",
        "native": "English",
        "sample_prompts": [
            "How do Smart Alerts work?",
            "How do I register as a donor?",
            "Show live BloodLink status",
        ],
    },
    "Hindi": {
        "bcp47": "hi-IN",
        "native": "हिन्दी (Hindi)",
        "sample_prompts": [
            "स्मार्ट अलर्ट कैसे काम करते हैं?",
            "रक्तदाता के रूप में पंजीकरण कैसे करें?",
            "लाइव स्थिति बताएं",
        ],
    },
    "Tamil": {
        "bcp47": "ta-IN",
        "native": "தமிழ் (Tamil)",
        "sample_prompts": [
            "ஸ்மார்ட் எச்சரிக்கைகள் எப்படி செயல்படும்?",
            "தானம் செய்பவராக பதிவு செய்வது எப்படி?",
            "நேரலை நிலை காட்டு",
        ],
    },
    "Telugu": {
        "bcp47": "te-IN",
        "native": "తెలుగు (Telugu)",
        "sample_prompts": [
            "స్మార్ట్ అలర్ట్‌లు ఎలా పని చేస్తాయి?",
            "దాతగా ఎలా నమోదు చేసుకోవాలి?",
            "లైవ్ స్థితి చూపించు",
        ],
    },
    "Kannada": {
        "bcp47": "kn-IN",
        "native": "ಕನ್ನಡ (Kannada)",
        "sample_prompts": [
            "ಸ್ಮಾರ್ಟ್ ಎಚ್ಚರಿಕೆಗಳು ಹೇಗೆ ಕೆಲಸ ಮಾಡುತ್ತವೆ?",
            "ದಾನಿಯಾಗಿ ನೋಂದಾಯಿಸುವುದು ಹೇಗೆ?",
            "ಲೈವ್ ಸ್ಥಿತಿ ತೋರಿಸಿ",
        ],
    },
}


def render_voice_widget(
    language: str,
    text_to_speak: str = "",
    latest_notification_text: str = "",
    all_unread_text: str = "",
    show_mic: bool = True,
) -> None:
    """Render LIFE AI Web Speech API console with TTS, STT, and notification voice playback."""
    cfg = LANGUAGE_CONFIG.get(language, LANGUAGE_CONFIG["English"])
    bcp47 = cfg["bcp47"]
    safe_reply = json.dumps(text_to_speak or "")
    safe_latest = json.dumps(latest_notification_text or "No notifications available.")
    safe_unread = json.dumps(all_unread_text or "You have no unread notifications.")
    safe_lang_label = html.escape(cfg["native"])

    mic_btn = (
        f'<button onclick="startMic()" style="background:#0F172A;color:#FBBF24;border:1px solid #F59E0B;border-radius:8px;padding:7px 12px;font-weight:600;cursor:pointer;font-size:12.5px;">🎙️ Mic ({bcp47})</button>'
        if show_mic
        else ""
    )

    widget_html = f"""
    <div style="
        background: linear-gradient(135deg, #091124 0%, #161F3D 100%);
        border: 1px solid rgba(245, 158, 11, 0.45);
        border-radius: 14px;
        padding: 14px 16px;
        color: #F8FAFC;
        font-family: Inter, system-ui, sans-serif;
    ">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
            <div>
                <div style="font-size:11.5px; text-transform:uppercase; letter-spacing:0.08em; color:#FBBF24; font-weight:700;">
                    LIFE AI Voice Console • {safe_lang_label} ({bcp47})
                </div>
                <div id="voice-status" style="font-size:12.5px; color:#CBD5E1; margin-top:3px;">
                    Ready for voice playback or microphone input.
                </div>
            </div>
            <div style="display:flex; flex-wrap:wrap; gap:6px;">
                <button onclick="speakText(replyText)" style="background:linear-gradient(135deg,#B91C3C,#E11D48);color:white;border:none;border-radius:8px;padding:7px 12px;font-weight:600;cursor:pointer;font-size:12.5px;">
                    🔊 Speak Reply
                </button>
                <button onclick="speakText(latestNotif)" style="background:#1E293B;color:#FDA4AF;border:1px solid #E11D48;border-radius:8px;padding:7px 12px;font-weight:600;cursor:pointer;font-size:12.5px;">
                    🔔 Read Latest Alert
                </button>
                <button onclick="speakText(allUnread)" style="background:#1E293B;color:#93C5FD;border:1px solid #3B82F6;border-radius:8px;padding:7px 12px;font-weight:600;cursor:pointer;font-size:12.5px;">
                    📢 Read All Unread
                </button>
                <button onclick="stopSpeaking()" style="background:#1E293B;color:#E2E8F0;border:1px solid #475569;border-radius:8px;padding:7px 12px;font-weight:600;cursor:pointer;font-size:12.5px;">
                    ⏹ Stop
                </button>
                {mic_btn}
            </div>
        </div>
        <div id="transcript-box" style="margin-top:8px;padding:8px 10px;background:rgba(5,9,20,0.7);border-radius:8px;border:1px solid rgba(148,163,184,0.2);font-size:12.5px;color:#94A3B8;display:none;"></div>
    </div>

    <script>
        const replyText = {safe_reply};
        const latestNotif = {safe_latest};
        const allUnread = {safe_unread};
        const langCode = "{bcp47}";

        function speakText(txt) {{
            const statusEl = document.getElementById("voice-status");
            if (!("speechSynthesis" in window)) {{
                statusEl.innerText = "Speech synthesis unsupported in this browser (text fallback active).";
                return;
            }}
            if (!txt) {{
                statusEl.innerText = "Nothing to read aloud yet.";
                return;
            }}
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(txt);
            utter.lang = langCode;
            utter.rate = 0.98;
            utter.onstart = () => {{ statusEl.innerText = "Speaking in " + langCode + "..."; }};
            utter.onend = () => {{ statusEl.innerText = "Voice playback complete."; }};
            utter.onerror = () => {{ statusEl.innerText = "Browser voice unavailable for " + langCode + "; text displayed."; }};
            window.speechSynthesis.speak(utter);
        }}

        function stopSpeaking() {{
            if ("speechSynthesis" in window) {{
                window.speechSynthesis.cancel();
                document.getElementById("voice-status").innerText = "Voice playback stopped.";
            }}
        }}

        function startMic() {{
            const statusEl = document.getElementById("voice-status");
            const box = document.getElementById("transcript-box");
            const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
            if (!SpeechRecognition) {{
                statusEl.innerText = "Speech recognition unsupported in this browser; please use text input below.";
                return;
            }}
            const rec = new SpeechRecognition();
            rec.lang = langCode;
            rec.interimResults = false;
            rec.maxAlternatives = 1;
            statusEl.innerText = "Listening in " + langCode + "...";
            rec.onresult = (e) => {{
                const transcript = e.results[0][0].transcript;
                box.style.display = "block";
                box.innerHTML = "<strong style='color:#FBBF24;'>Heard:</strong> " + transcript + " <span style='color:#64748B;'>(paste into chat box below)</span>";
                statusEl.innerText = "Speech captured.";
            }};
            rec.onerror = (e) => {{
                statusEl.innerText = "Mic fallback: " + e.error + " (use text input below).";
            }};
            rec.start();
        }}
    </script>
    """
    components.html(widget_html, height=132)
