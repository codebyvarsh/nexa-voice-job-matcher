import base64
import io
import json
import os
import re
import tomllib
from fastapi import FastAPI, File, Form, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from gtts import gTTS
from openai import OpenAI
import requests

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def get_secret_or_env(name: str) -> str:
  env_val = (os.getenv(name) or "").strip()
  if env_val and "your-real-key" not in env_val and "your-act" not in env_val:
    return env_val
  secrets_path = os.path.join(".streamlit", "secrets.toml")
  if os.path.exists(secrets_path):
    with open(secrets_path, "rb") as f:
      file_val = (tomllib.load(f).get(name) or "").strip()
      if (
          file_val
          and "your-real-key" not in file_val
          and "your-act" not in file_val
      ):
        return file_val
  return ""


@app.get("/")
def serve_home():
  return FileResponse("index.html")


LANG_META = {
    "te": ("Telugu", "te"),
    "hi": ("Hindi", "hi"),
    "ta": ("Tamil", "ta"),
    "kn": ("Kannada", "kn"),
    "mr": ("Marathi", "mr"),
    "en": ("English", "en"),
}

REGIONAL_ROLE_MAP = {
    "ప్లంబర్": "Plumber",
    "మెకానిక్": "Mechanic",
    "టైలర్": "Tailor",
    "టేలర్": "Tailor",
    "ఎలక్ట్రీషియన్": "Electrician",
    "డ్రైవర్": "Driver",
    "వంట": "Cook",
    "హెయిర్ స్టైలిస్ట్": "Hair Stylist",
    "పెయింటర్": "Painter",
    "కార్పెంటర్": "Carpenter",
    "డెలివరీ": "Delivery",
    "प्लंबर": "Plumber",
    "मैकेनिक": "Mechanic",
    "टेलर": "Tailor",
    "दर्जी": "Tailor",
    "इलेक्ट्रीशियन": "Electrician",
    "ड्राइवर": "Driver",
    "रसोइया": "Cook",
    "पेंटर": "Painter",
    "डिलीवरी": "Delivery",
}

KNOWN_AREAS = {
    "hyderabad": "Hyderabad",
    "secunderabad": "Secunderabad",
    "gachibowli": "Gachibowli",
    "madhapur": "Madhapur",
    "kukatpally": "Kukatpally",
    "ameerpet": "Ameerpet",
    "begumpet": "Begumpet",
    "miyapur": "Miyapur",
    "lb nagar": "LB Nagar",
    "uppal": "Uppal",
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "chennai": "Chennai",
    "mumbai": "Mumbai",
    "pune": "Pune",
    "delhi": "Delhi",
    "హైదరాబాద్": "Hyderabad",
    "సికింద్రాబాద్": "Secunderabad",
    "కూకట్ పల్లి": "Kukatpally",
    "हैदराबाद": "Hyderabad",
    "सिकंदराबाद": "Secunderabad",
}


def resolve_language(query: str, lang_hint: str = "en-IN", prev_lang: str = ""):
  text = (query or "").strip()
  lower = text.lower()

  if any("\u0c00" <= ch <= "\u0c7f" for ch in text):
    return "te", "Telugu"
  if any("\u0900" <= ch <= "\u097f" for ch in text):
    return "hi", "Hindi"
  if any("\u0b80" <= ch <= "\u0bff" for ch in text):
    return "ta", "Tamil"
  if any("\u0c80" <= ch <= "\u0cff" for ch in text):
    return "kn", "Kannada"

  tokens = lower.split()
  if any(
      w in tokens
      for w in [
          "nenu",
          "nen",
          "naaku",
          "naa",
          "kavali",
          "pani",
          "chesta",
          "chesthanu",
          "meeru",
          "em",
          "chestharu",
          "lo",
      ]
  ):
    return "te", "Telugu"
  if any(
      w in tokens
      for w in ["chahiye", "kaam", "mujhe", "mera", "mein", "main", "rozana"]
  ):
    return "hi", "Hindi"

  hint_prefix = (lang_hint or "").split("-")[0].lower()
  if hint_prefix in LANG_META and hint_prefix != "en":
    name, code = LANG_META[hint_prefix]
    return code, name

  if prev_lang in LANG_META:
    name, code = LANG_META[prev_lang]
    return code, name

  return "en", "English"


def _looks_like_pay_or_exp(text: str, lower: str) -> bool:
  pay_words = [
      "₹",
      "rs",
      "pay",
      "daily",
      "day",
      "month",
      "monthly",
      "expect",
      "expecting",
      "salary",
      "rupees",
      "roju",
      "nelaki",
      "hundred",
      "thousand",
      "రోజు",
      "నెల",
      "रुपये",
      "रोज",
      "महीना",
  ]
  exp_words = [
      "experience",
      "exp",
      "fresher",
      "year",
      "years",
      "yr",
      "yrs",
      "month",
      "months",
      "एक्सपीरियंस",
      "अनुभव",
      "అనుభవం",
      "ఫ్రెషర్",
      "फ्रेशर",
  ]
  return any(w in lower for w in pay_words + exp_words) or any(
      w in text for w in pay_words + exp_words
  )


def _match_known_area(text: str, lower: str) -> str:
  for key, canonical in KNOWN_AREAS.items():
    if re.search(rf"(?<!\w){re.escape(key)}(?!\w)", lower) or key in text:
      return canonical
  return ""


def extract_turn_fields(query: str, current_state: dict):
  text = (query or "").strip()
  lower = text.lower()

  role = (current_state.get("role") or "").strip()
  experience = (current_state.get("experience") or "").strip()
  expected_pay = (current_state.get("expected_pay") or "").strip()
  area = (current_state.get("area") or "").strip()
  work_type = (current_state.get("work_type") or "").strip()
  last_asked = (current_state.get("last_asked") or "").strip()

  if not role:
    for reg_word, eng_role in REGIONAL_ROLE_MAP.items():
      if reg_word in text:
        role = eng_role
        break

  has_pay_context = any(
      k in lower
      for k in [
          "₹",
          "rs",
          "pay",
          "daily",
          "day",
          "month",
          "monthly",
          "expect",
          "expecting",
          "kavali",
          "chahiye",
          "salary",
          "rupees",
          "roju",
          "nelaki",
          "hundred",
          "thousand",
      ]
  ) or any(w in text for w in ["రోజు", "నెల", "रुपये", "रोज", "महीना"])

  has_exp_context = bool(
      re.search(
          r"\b(?:no experience|have no experience|zero experience|fresher|beginner|newbie|starting out|ledhu|ledu|kotha|nahi|nahin|years?|yrs?|months?|mos?)\b",
          lower,
      )
      or any(
          w in text
          for w in [
              "లేదు",
              "ఫ్రెషర్",
              "नहीं",
              "फ्रेशर",
              "एक्सपीरियंस",
              "अनुभव",
              "అనుభవం",
          ]
      )
  )

  if not experience and (last_asked == "experience" or has_exp_context):
    if re.search(
        r"\b(?:no experience|have no experience|zero experience|fresher|beginner|newbie|starting out|ledhu|ledu|kotha|nahi|nahin)\b",
        lower,
    ) or any(w in text for w in ["లేదు", "ఫ్రెషర్", "नहीं", "फ्रेशर"]):
      experience = "Fresher (No Exp)"
    else:
      exp_match = re.search(
          r"\b(\d+\s*(?:\+|plus)?\s*(?:years?|yrs?|months?|mos?|samvatsaralu|saal))\b",
          lower,
      )
      if exp_match:
        experience = exp_match.group(1).title()
      elif last_asked == "experience" and text:
        bare_num = re.search(r"\b(\d{1,3})\b", lower)
        if bare_num and not has_pay_context:
          n = int(bare_num.group(1))
          experience = "Fresher (No Exp)" if n == 0 else f"{n} Years"
        else:
          experience = text.strip()

  pay_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d[\d,]*)", lower)
  if (
      not expected_pay
      and pay_match
      and (last_asked == "expected_pay" or (has_pay_context and not has_exp_context))
  ):
    amt = pay_match.group(1).replace(",", "")
    if amt.isdigit() and int(amt) >= 50:
      formatted_amt = f"₹{int(amt):,}"
      if any(w in lower for w in ["month", "monthly", "nelaki"]) or any(
          w in text for w in ["నెల", "महीना"]
      ):
        expected_pay = f"{formatted_amt} / month"
        work_type = work_type or "Full-Time"
      else:
        expected_pay = f"{formatted_amt} / day"
        work_type = work_type or "Daily Pay"
  elif not expected_pay and last_asked == "expected_pay" and text:
    expected_pay = text.strip()

  stop_words = {
      "a",
      "an",
      "the",
      "i",
      "am",
      "im",
      "i'm",
      "nenu",
      "nen",
      "naaku",
      "naa",
      "meeru",
      "em",
      "chestharu",
      "chesthunnaru",
      "kavali",
      "pani",
      "chesta",
      "chesthanu",
      "job",
      "jobs",
      "work",
      "in",
      "at",
      "near",
      "around",
      "lo",
      "lonu",
      "for",
      "me",
      "please",
      "find",
      "want",
      "looking",
      "have",
      "no",
      "experience",
      "exp",
      "fresher",
      "beginner",
      "full",
      "time",
      "part",
      "daily",
      "pay",
      "chahiye",
      "kaam",
      "expect",
      "expecting",
      "rs",
      "rupees",
      "month",
      "monthly",
      "year",
      "years",
      "yr",
      "yrs",
      "day",
      "per",
      "and",
      "or",
      "what",
      "do",
      "u",
      "you",
  }

  known = _match_known_area(text, lower)
  if known and not area:
    area = known

  lo_match = re.search(r"\b([a-zA-Z]{3,20})\s+lo\b", lower)
  prep_match = re.search(
      r"\b(?:in|at|near|around)\s+([a-zA-Z][a-zA-Z\s]{2,25}?)(?=\s+(?:with|for|within|\d+|job|jobs|work|kavali|full|part|daily)\b|$)",
      lower,
  )

  raw_area = ""
  if prep_match:
    raw_area = prep_match.group(1).strip()
  elif lo_match:
    candidate = lo_match.group(1).strip()
    if candidate not in stop_words:
      raw_area = candidate

  if raw_area and not area:
    cleaned_area_words = [
        w for w in raw_area.split() if w not in stop_words and not w.isdigit()
    ]
    if cleaned_area_words:
      area = " ".join(w.capitalize() for w in cleaned_area_words)

  if not role and text and last_asked in {"", "role"}:
    working = lower
    if raw_area:
      working = working.replace(raw_area, " ")
    working = re.sub(
        r"\b\d+\s*(?:years?|yrs?|months?|mos?|rs|rupees)\b", " ", working
    )
    working = re.sub(r"[^a-zA-Z\u0900-\u097F\u0C00-\u0C7F\s]", " ", working)
    role_words = [
        w
        for w in working.split()
        if w not in stop_words
        and w not in {"meeru", "em", "chestharu", "chesthunnaru"}
        and len(w) >= 2
    ]
    if role_words:
      role = " ".join(w.capitalize() for w in role_words[:2])
    else:
      role = "General Work"

  if not area and text and (last_asked == "area" or known):
    if known:
      area = known
    elif not _looks_like_pay_or_exp(text, lower):
      area_words = [
          w
          for w in re.sub(
              r"[^a-zA-Z\u0900-\u097F\u0C00-\u0C7F\s]", " ", lower
          ).split()
          if w not in stop_words and not w.isdigit() and len(w) >= 2
      ]
      if area_words:
        area = " ".join(w.capitalize() for w in area_words[:2])

  return {
      "role": role,
      "experience": experience,
      "expected_pay": expected_pay,
      "area": area,
      "work_type": work_type or "Immediate / Local",
      "last_asked": last_asked,
  }


def _clean_search_role(role: str) -> str:
  cleaned = re.sub(r"^(?:as|a|an)\s+", "", (role or "").strip(), flags=re.I)
  return cleaned.strip() or "Technician"


def _clean_search_area(area: str) -> str:
  a = (area or "").strip()
  if not a or a.isdigit() or _looks_like_pay_or_exp(a, a.lower()):
    return "Hyderabad"
  return a


def fetch_live_jobs(state: dict):
  role = _clean_search_role(state["role"])
  area = _clean_search_area(state["area"])
  pay = state["expected_pay"]

  rapid_key = get_secret_or_env("RAPIDAPI_KEY")
  adzuna_id = get_secret_or_env("ADZUNA_APP_ID")
  adzuna_key = get_secret_or_env("ADZUNA_APP_KEY")

  if rapid_key:
    try:
      for q in [
          f"{role} jobs in {area} India",
          f"{role} jobs in Hyderabad India",
          f"{role} jobs India",
      ]:
        resp = requests.get(
            "https://jsearch.p.rapidapi.com/search",
            headers={
                "X-RapidAPI-Key": rapid_key,
                "X-RapidAPI-Host": "jsearch.p.rapidapi.com",
            },
            params={
                "query": q,
                "country": "in",
                "page": "1",
                "num_pages": "1",
            },
            timeout=10,
        )
        resp.raise_for_status()
        items = resp.json().get("data") or []
        if items:
          jobs = []
          for job in items[:6]:
            city = job.get("job_city") or area
            country = job.get("job_country") or "IN"
            min_sal = job.get("job_min_salary")
            max_sal = job.get("job_max_salary")
            period = (job.get("job_salary_period") or "").lower()
            if min_sal and max_sal:
              pay_label = f"₹{int(min_sal):,} – ₹{int(max_sal):,} {period}".strip()
            elif min_sal:
              pay_label = f"From ₹{int(min_sal):,} {period}".strip()
            else:
              pay_label = f"Target: {pay}"

            jobs.append({
                "title": job.get("job_title") or role,
                "employer": job.get("employer_name") or "Verified Employer",
                "area": f"{city}, {country}",
                "pay": pay_label,
                "timing": job.get("job_employment_type") or "Live Posting",
                "tag": "Live Listing",
                "apply_url": job.get("job_apply_link") or "",
            })
          return jobs, None
      return [], None
    except Exception as exc:
      return [], f"Live job search error (JSearch): {exc}"

  if adzuna_id and adzuna_key:
    try:
      attempts = [
          {"what": role, "where": area},
          {"what": role, "where": "Hyderabad"},
          {"what": role},
      ]
      for params_extra in attempts:
        resp = requests.get(
            "https://api.adzuna.com/v1/api/jobs/in/search/1",
            params={
                "app_id": adzuna_id,
                "app_key": adzuna_key,
                "results_per_page": 6,
                **params_extra,
            },
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json().get("results") or []
        if results:
          jobs = []
          for job in results[:6]:
            sal_min = job.get("salary_min")
            sal_max = job.get("salary_max")
            if sal_min and sal_max:
              pay_label = f"₹{int(sal_min):,} – ₹{int(sal_max):,}"
            else:
              pay_label = f"Target: {pay}"

            loc = (job.get("location") or {}).get("display_name") or area
            company = (job.get("company") or {}).get("display_name") or "Employer"
            jobs.append({
                "title": job.get("title") or role,
                "employer": company,
                "area": loc,
                "pay": pay_label,
                "timing": job.get("contract_time") or "Live Posting",
                "tag": "Live Listing",
                "apply_url": job.get("redirect_url") or "",
            })
          return jobs, None
      return [], None
    except Exception as exc:
      return [], f"Live job search error (Adzuna): {exc}"

  return (
      [],
      "Set RAPIDAPI_KEY (for JSearch) or ADZUNA_APP_ID + ADZUNA_APP_KEY in your"
      " environment to fetch live job openings.",
  )


def build_follow_up_question(lang_code: str, missing_field: str, state: dict):
  role = _clean_search_role(state.get("role") or "work")
  if lang_code == "te":
    if missing_field == "role":
      return "మీరు ఏ పని చేస్తారు? ఉదాహరణకు ప్లంబర్, మెకానిక్ లేదా టైలర్ అని చెప్పండి."
    if missing_field == "experience":
      return (
          f"{role} పనిలో మీకు ఎంత అనుభవం ఉంది? లేదా ఫ్రెషర్ అయితే అలా చెప్పండి."
      )
    if missing_field == "expected_pay":
      return "రోజుకు లేదా నెలకు మీరు ఎంత డబ్బు ఆశిస్తున్నారు?"
    return "మీరు ఏ ప్రాంతంలో పని చేయాలనుకుంటున్నారు? ఏరియా పేరు చెప్పండి."

  if lang_code == "hi":
    if missing_field == "role":
      return "आप कौन सा काम करते हैं? जैसे प्लंबर, मैकेनिक या टेलर बताइए।"
    if missing_field == "experience":
      return f"{role} के काम में आपका कितना अनुभव है? या फ्रेशर हैं तो बताइए।"
    if missing_field == "expected_pay":
      return "आप रोज़ या महीने के हिसाब से कितने पैसे चाहते हैं?"
    return "आपको किस इलाके या एरिया में काम चाहिए? जगह का नाम बताइए।"

  if missing_field == "role":
    return (
        "What work or trade do you do? For example, say plumber, mechanic, or"
        " tailor."
    )
  if missing_field == "experience":
    return (
        f"How much experience do you have as a {role}, or are you a fresher?"
    )
  if missing_field == "expected_pay":
    return "How much pay are you expecting per day or per month?"
  return "Which area or location do you want to work in?"


def build_final_reply(lang_code: str, state: dict, count: int, config_note: str):
  role = _clean_search_role(state["role"])
  exp = state["experience"]
  pay = state["expected_pay"]
  area = _clean_search_area(state["area"])
  if config_note and count == 0:
    if lang_code == "te":
      return f"{area}లో {role} కోసం లైవ్ జాబ్ API కీ ఇంకా సెట్ చేయలేదు."
    if lang_code == "hi":
      return f"{area} में {role} के लिए लाइव जॉब API की अभी सेट नहीं है।"
    return (
        f"Ready to search {role} in {area}, but no live job API key is"
        " configured yet."
    )

  if lang_code == "te":
    return f"{area}లో {role} ({exp}, {pay}) కోసం {count} లైవ్ పనులు దొరికాయి."
  if lang_code == "hi":
    return f"{area} में {role} ({exp}, {pay}) के लिए {count} लाइव काम मिले हैं।"
  return f"Found {count} live {role.lower()} openings ({exp}, {pay}) in {area}."


def synthesize_tts(text: str, lang_code: str):
  for code in [lang_code, "en"]:
    try:
      tts = gTTS(text=text, lang=code)
      mp3_fp = io.BytesIO()
      tts.write_to_fp(mp3_fp)
      mp3_fp.seek(0)
      return base64.b64encode(mp3_fp.read()).decode("utf-8")
    except Exception:
      continue
  return ""


@app.post("/api/match")
async def match_opportunities(
    text: str = Form(default=""),
    state_json: str = Form(default="{}"),
    lang_hint: str = Form(default="en-IN"),
    prev_lang: str = Form(default=""),
    audio: UploadFile = File(default=None),
):
  is_voice = audio is not None
  user_query = text.strip()
  openai_key = get_secret_or_env("OPENAI_API_KEY")

  if audio is not None and not user_query:
    try:
      audio_bytes = await audio.read()
      if audio_bytes and len(audio_bytes) > 200:
        if openai_key:
          client = OpenAI(api_key=openai_key)
          filename = audio.filename or "speech.wav"
          audio_file = io.BytesIO(audio_bytes)
          audio_file.name = filename
          whisper_lang = (lang_hint or "").split("-")[0].lower()
          kwargs = {"model": "whisper-1", "file": audio_file}
          if whisper_lang in {"te", "hi", "ta", "kn", "mr", "en"}:
            kwargs["language"] = whisper_lang
          transcript = client.audio.transcriptions.create(**kwargs)
          user_query = (transcript.text or "").strip()
        else:
          user_query = (
              "[Voice audio captured - add OPENAI_API_KEY to transcribe audio on"
              " server]"
          )
    except Exception as exc:
      print("Whisper error:", exc)

  try:
    current_state = json.loads(state_json) if state_json else {}
    if not isinstance(current_state, dict):
      current_state = {}
  except Exception:
    current_state = {}

  lang_code, language_name = resolve_language(
      user_query, lang_hint=lang_hint, prev_lang=prev_lang
  )
  updated_state = extract_turn_fields(user_query, current_state)

  missing_field = None
  if not updated_state["role"]:
    missing_field = "role"
  elif not updated_state["experience"]:
    missing_field = "experience"
  elif not updated_state["expected_pay"]:
    missing_field = "expected_pay"
  elif not updated_state["area"]:
    missing_field = "area"

  updated_state["last_asked"] = missing_field or ""
  complete = missing_field is None
  config_note = ""

  if not complete:
    reply_text = build_follow_up_question(lang_code, missing_field, updated_state)
    english_summary = (
        f"Asking for {missing_field.replace('_', ' ')} in {language_name}."
    )
    jobs = []
  else:
    jobs, config_note = fetch_live_jobs(updated_state)
    reply_text = build_final_reply(
        lang_code, updated_state, len(jobs), config_note
    )
    english_summary = config_note or (
        f"Searched live openings for {_clean_search_role(updated_state['role'])}"
        f" ({updated_state['experience']}, {updated_state['expected_pay']}) in"
        f" {_clean_search_area(updated_state['area'])}."
    )

  audio_base64 = synthesize_tts(reply_text, lang_code)

  return {
      "transcribed_text": user_query,
      "language_name": language_name,
      "lang_code": lang_code,
      "complete": complete,
      "regional_reply": reply_text,
      "english_reply": english_summary,
      "state": updated_state,
      "profile": {
          "role": (
              _clean_search_role(updated_state["role"])
              if updated_state["role"]
              else "Pending..."
          ),
          "experience": updated_state["experience"] or "Pending...",
          "expected_pay": updated_state["expected_pay"] or "Pending...",
          "location": updated_state["area"] or "Pending...",
          "work_type": updated_state["work_type"],
      },
      "jobs": jobs,
      "audio_base64": audio_base64,
      "is_voice": is_voice,
  }