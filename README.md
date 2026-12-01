# NEXA — Guided Voice Job Matcher

Voice-first job discovery prototype supporting Telugu, Hindi, Tamil, Kannada, Marathi, and English. NEXA guides users step by step through **Role**, **Experience**, **Expected Pay**, and **Area**, then queries live job listings via Adzuna or JSearch.

## Run Locally

1. Set your Adzuna environment variables (replace with your own free developer credentials):

~~~powershell
$env:ADZUNA_APP_ID="your_id"
$env:ADZUNA_APP_KEY="your_key"
python -m uvicorn backend:app --reload
~~~

2. Open `http://127.0.0.1:8000` in **Google Chrome** or **Microsoft Edge** and allow microphone access.
