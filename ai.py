import json
import os

from openai import OpenAI


def create_client():
    """
    Creates the OpenAI client using the API key
    stored in the environment.
    """

    api_key = os.getenv("OPENAI_API_KEY")

    if not api_key:
        raise ValueError(
            "OPENAI_API_KEY is not set."
        )

    return OpenAI(api_key=api_key)


def extract_worker_profile(text):
    """
    Converts natural language from a worker
    into a structured worker profile.
    """

    client = create_client()

    prompt = f"""
You are NEXA, a voice-first employment assistant
for informal and skilled workers in India.

Understand the worker's message even if it contains:
- Telugu
- English
- Telugu-English mixed speech
- Informal wording
- Spelling mistakes
- Natural conversational language

Extract ONLY information that is actually present.

Return valid JSON with exactly these fields:

{{
    "skill": "",
    "experience": null,
    "location": "",
    "travel_radius_km": null,
    "minimum_pay": null,
    "availability": "",
    "work_preference": "",
    "additional_skills": []
}}

Rules:
- Do not invent missing information.
- Keep experience as a number of years.
- Keep minimum_pay as a number.
- Keep travel_radius_km as a number.
- If something is unknown, use null for numbers and "" for text.
- Put additional skills in the list.
- Return JSON only.

Worker message:
{text}
"""

    response = client.responses.create(
        model="gpt-5-mini",
        input=prompt
    )

    result = response.output_text

    try:
        return json.loads(result)

    except json.JSONDecodeError:
        raise ValueError(
            "AI returned invalid JSON."
        )