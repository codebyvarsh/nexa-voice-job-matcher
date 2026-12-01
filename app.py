import io
import json
from gtts import gTTS
from openai import OpenAI
import streamlit as st

st.set_page_config(page_title="NEXA", page_icon="🎙️", layout="centered")

# --- MINIMALIST, HIGH-CONTRAST UI ---
st.markdown(
    """
<style>
    #MainMenu, footer, header, [data-testid="stSidebar"] {display: none !important;}
    .stApp {
        background: radial-gradient(circle at top, #1e1b4b 0%, #090d16 100%);
        color: #f8fafc;
    }
    .block-container {
        max-width: 720px;
        padding-top: 2.5rem;
        padding-bottom: 2rem;
    }
    .nexa-title {
        text-align: center;
        font-size: 2.6rem;
        font-weight: 800;
        letter-spacing: -0.03em;
        margin-bottom: 0.2rem;
    }
    .nexa-sub {
        text-align: center;
        color: #94a3b8;
        font-size: 1.05rem;
        margin-bottom: 2rem;
    }
    .reply-card {
        background: rgba(30, 41, 59, 0.75);
        border: 1px solid rgba(56, 189, 248, 0.35);
        border-radius: 16px;
        padding: 1.4rem;
        margin-top: 1.2rem;
    }
    .lang-badge {
        display: inline-block;
        background: #0284c7;
        color: white;
        font-size: 0.75rem;
        font-weight: 700;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        margin-bottom: 0.6rem;
        text-transform: uppercase;
    }
    .stButton>button {
        background: linear-gradient(90deg, #0284c7, #6366f1);
        color: white;
        border: none;
        border-radius: 12px;
        padding: 0.7rem 1.5rem;
        font-weight: 600;
        width: 100%;
    }
</style>
""",
    unsafe_allow_html=True,
)

client = OpenAI(api_key=st.secrets["OPENAI_API_KEY"])

st.markdown('<div class="nexa-title">🎙️ NEXA</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="nexa-sub">Speak in Telugu, Hindi, or English — or type below</div>',
    unsafe_allow_html=True,
)

# --- VOICE INPUT ---
audio_bytes = st.audio_input("Tap mic to speak your work, experience & area")

# --- TEXT INPUT ---
typed_text = st.text_input(
    "Or type here:",
    placeholder="Ex: Nenu Uppal lo plumber ni, 5 years experience undi...",
    label_visibility="collapsed",
)
search_clicked = st.button("Find Opportunities")


def generate_bilingual_response(user_text: str, is_voice: bool):
  prompt = f"""
    You are NEXA, a friendly voice assistant connecting workers in India to local jobs.
    User input: "{user_text}"

    Tasks:
    1. Detect the primary language spoken/written by the user (e.g., Telugu, Hindi, Tamil, Kannada, English).
    2. Return the ISO 639-1 code for gTTS ("te" for Telugu, "hi" for Hindi, "ta" for Tamil, "kn" for Kannada, "en" for English).
    3. Write a warm, natural spoken reply in that exact regional language (using native script like తెలుగు or हिन्दी, or English if they spoke English) with 2 realistic local job matches (including area and daily/monthly pay in ₹). Keep it concise and easy to listen to.
    4. Write the exact same reply translated into clear English.

    Respond strictly in valid JSON with keys:
    "language_name", "lang_code", "regional_reply", "english_reply"
    """
  res = client.chat.completions.create(
      model="gpt-4o-mini",
      response_format={"type": "json_object"},
      messages=[{"role": "user", "content": prompt}],
  )
  data = json.loads(res.choices[0].message.content)

  # Speak out loud automatically if the user used the microphone
  if is_voice:
    tts = gTTS(text=data["regional_reply"], lang=data.get("lang_code", "en"))
    mp3_fp = io.BytesIO()
    tts.write_to_fp(mp3_fp)
    mp3_fp.seek(0)
    st.audio(mp3_fp.read(), format="audio/mp3", autoplay=True)

  # Display Regional Language Card (if not already English)
  if data.get("lang_code") != "en":
    st.markdown(
        f"""
        <div class="reply-card">
            <span class="lang-badge">{data['language_name']}</span>
            <div style="font-size:1.1rem; line-height:1.6;">{data['regional_reply']}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

  # Always display English Card below
  st.markdown(
      f"""
    <div class="reply-card">
        <span class="lang-badge">English</span>
        <div style="font-size:1.05rem; line-height:1.6;">{data['english_reply']}</div>
    </div>
    """,
      unsafe_allow_html=True,
  )


# --- EXECUTION FLOW ---
if audio_bytes is not None:
  audio_id = hash(audio_bytes.getvalue())
  if st.session_state.get("last_audio_id") != audio_id:
    st.session_state["last_audio_id"] = audio_id
    with st.spinner("Listening & finding matches..."):
      transcript = client.audio.transcriptions.create(
          model="whisper-1", file=audio_bytes
      )
      st.caption(f"🗣️ You said: *{transcript.text}*")
      generate_bilingual_response(transcript.text, is_voice=True)

elif search_clicked and typed_text.strip():
  with st.spinner("Finding matches..."):
    generate_bilingual_response(typed_text.strip(), is_voice=False)