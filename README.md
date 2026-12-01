# NEXA — Guided Voice Job Matcher

Voice-first job finder built for workers in India who prefer speaking in their own language instead of typing filters. Right now it handles Telugu, Hindi, Tamil, Kannada, Marathi, and English, asks a few quick questions to narrow down what a person wants, and pulls live job listings.

## How It Works
Instead of throwing a giant search form at someone, NEXA walks through four things step by step:
- **Role** (plumber, mechanic, electrician, driver, tailor, etc.)
- **Experience** (including freshers with no experience)
- **Expected pay** (daily or monthly)
- **Area** (where they want to work)

Once those are clear, it looks up live openings and reads back the response with `gTTS` alongside the cards on screen.

## What's Inside
- `backend.py` — FastAPI app, language/slot extraction, live job API calls (Adzuna / JSearch), and `gTTS` audio responses
- `matcher.py` — Scoring logic for skills, experience, pay, and location
- `ai.py` — OpenAI client helper and profile extraction from natural speech
- `index.html` — Frontend UI with voice input, status updates, and job cards
- `jobs.json` — Empty list placeholder (`[]`) since listings come from live APIs
- `requirements.txt` — Python packages needed to run the app

## Running Locally

Install dependencies:
```powershell
pip install -r requirements.txt
```

Set your keys in PowerShell before starting the server (don't commit real keys or `secrets.toml`):
```powershell
$env:OPENAI_API_KEY="your_openai_key"
$env:ADZUNA_APP_ID="your_adzuna_app_id"
$env:ADZUNA_APP_KEY="your_adzuna_app_key"
```
*(You can also set `RAPIDAPI_KEY` if using JSearch.)*

Start the backend:
```powershell
python -m uvicorn backend:app --reload
```

Open `http://127.0.0.1:8000` in Chrome or Edge and allow mic access.
