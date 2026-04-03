import os
def load_api_key(debug=False):
    try:
        key_path = r"D:\Market Scopping and Research\EICH 3 Development\EICH_3_Development\Gemini API Key.txt"

        if debug:
            print(f"[DEBUG] Loading API key from: {key_path}")

        with open(key_path, "r") as f:
            api_key = f.read().strip()

        if not api_key:
            raise ValueError("API key file is empty")

        return api_key

    except Exception as e:
        print(f"[ERROR] Failed to load API key: {e}")
        return None
"""
EICH SYSTEM
STEP 3 — AI IDENTIFIER

Purpose
-------
Identify the correct institution entity and create a clean identity
anchor for downstream extraction.

This module:
1. Calls Gemini
2. Resolves ambiguity
3. Returns structured identity JSON

Output is used by:
→ entity_disambiguator
→ ai_extractor
"""


import requests
from bs4 import BeautifulSoup
import re
from src.ai_engine.website_validator import validate_website
from google import genai
from google.genai import types
import json

def identify_institution(institution_name: str, city: str, debug=False) -> dict:

    prompt = f"""
Identify the correct educational institution.

Input:
Institution Name: {institution_name}
City: {city}
Country: India

Use Google Search to find:
- Official website
- Affiliating university

Return ONLY valid JSON:
{{
  "official_name": "",
  "website": "",
  "city": "{city}",
  "state": "",
  "country": "India",
  "affiliating_university": "",
  "confidence_score": ""
}}
"""

    api_key = load_api_key(debug)
    if not api_key:
        raise ValueError("Gemini API key not found")
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=types.GenerateContentConfig(
            temperature=0.2,
            tools=[types.Tool(google_search=types.GoogleSearch())]
        )
    )

    raw = response.text

    if debug:
        print("[IDENTIFIER RAW OUTPUT]")
        print(raw)

    # CLEAN MARKDOWN WRAPPERS
    cleaned = raw.strip()

    if cleaned.startswith("```"):
        cleaned = cleaned.replace("```json", "").replace("```", "").strip()

    # EXTRACT JSON OBJECT SAFELY
    start = cleaned.find("{")
    end = cleaned.rfind("}") + 1

    if start != -1 and end != -1:
        cleaned = cleaned[start:end]

    try:
        data = json.loads(cleaned)
    except Exception as e:
        if debug:
            print("[ERROR] JSON parsing failed:", e)
        data = {}


    # NORMALIZE WEBSITE
    if data.get("website"):
        website = data["website"].strip()
        if not website.startswith("http"):
            website = "https://" + website
        data["website"] = website

    # ENSURE WWW PREFIX (OPTIONAL STANDARDIZATION)
    if data.get("website"):
        if "://" in data["website"]:
            protocol, rest = data["website"].split("://", 1)
            if not rest.startswith("www."):
                data["website"] = f"{protocol}://www.{rest}"

    # NORMALIZE CONFIDENCE SCORE
    if data.get("confidence_score") is not None:
        try:
            data["confidence_score"] = float(data["confidence_score"])
        except:
            data["confidence_score"] = 0.5

    return data


# ----------------------------------------
# TEST
# ----------------------------------------

if __name__ == "__main__":

    result = identify_institution("Loyola College", "Chennai")

    print("\n--- IDENTIFIED ENTITY ---\n")
    print(json.dumps(result, indent=2))
