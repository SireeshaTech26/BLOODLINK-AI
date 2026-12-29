"""Page 6: LIFE AI — Your BloodLink Multilingual Voice Assistant."""

from __future__ import annotations

from pathlib import Path
import uuid
import streamlit as st

import ai_assistant
import database as db
import voice_assistant

st.set_page_config(page_title="LIFE AI | BloodLink AI", page_icon="🎙️", layout="wide")
db.init_db()

css_path = Path(__file__).resolve().parent.parent / "assets" / "styles.css"
if css_path.exists():
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)

st.markdown(
    """
    <div class="bloodlink-hero">
        <h1>🎙️ LIFE AI — YOUR BLOODLINK ASSISTANT</h1>
        <p>Multilingual voice & chat assistant in English, Hindi, Tamil, Telugu, and Kannada. (Non-diagnostic navigation & alert guide)</p>
    </div>
    """,
    unsafe_allow_html=True,
)

if "life_session_id" not in st.session_state:
    st.session_state["life_session_id"] = str(uuid.uuid4())[:8]
if "life_chat" not in st.session_state:
    st.session_state["life_chat"] = []

col_lang, col_prompts = st.columns([1.0, 2.0])
with col_lang:
    selected_lang = st.selectbox(
        "Select Language",
        db.SUPPORTED_LANGUAGES,
        format_func=lambda k: voice_assistant.LANGUAGE_CONFIG[k]["native"],
    )
with col_prompts:
    st.markdown("#### Quick Prompts")
    prompts = voice_assistant.LANGUAGE_CONFIG[selected_lang]["sample_prompts"]
    p_cols = st.columns(len(prompts))
    for idx, p_text in enumerate(prompts):
        if p_cols[idx].button(p_text, key=f"qp_{selected_lang}_{idx}", use_container_width=True):
            res = ai_assistant.ask_life_ai(p_text, language=selected_lang, session_id=st.session_state["life_session_id"])
            st.session_state["life_chat"].append({"user": p_text, "assistant": res["reply"]})

donor_id = st.session_state.get("donor_id")
notifs = db.get_notifications(donor_id=donor_id) if donor_id else db.get_notifications()
unread_notifs = [n for n in notifs if not n["is_read"]]
latest_notif = notifs[0]["message"] if notifs else ""
unread_text = " ... ".join(n["message"] for n in unread_notifs) if unread_notifs else ""

last_reply = st.session_state["life_chat"][-1]["assistant"] if st.session_state["life_chat"] else ai_assistant.GREETINGS[selected_lang]
voice_assistant.render_voice_widget(
    language=selected_lang,
    text_to_speak=last_reply,
    latest_notification_text=latest_notif,
    all_unread_text=unread_text,
    show_mic=True,
)

user_input = st.chat_input(f"Ask LIFE AI in {selected_lang} (text fallback always available)...")
if user_input:
    res = ai_assistant.ask_life_ai(user_input, language=selected_lang, session_id=st.session_state["life_session_id"])
    st.session_state["life_chat"].append({"user": user_input, "assistant": res["reply"]})
    st.rerun()

st.markdown("#### Conversation")
if not st.session_state["life_chat"]:
    with st.chat_message("assistant", avatar="🩸"):
        st.write(ai_assistant.GREETINGS[selected_lang])
else:
    for turn in st.session_state["life_chat"]:
        with st.chat_message("user"):
            st.write(turn["user"])
        with st.chat_message("assistant", avatar="🩸"):
            st.write(turn["assistant"])
