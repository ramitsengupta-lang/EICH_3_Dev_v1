import re
import json

SOURCE_MAP = {
    "official_website": 0.90,
    "government": 0.85,
    "pdf": 0.80,
    "news": 0.70,
    "linkedin": 0.60,
    "education_portal": 0.50,
    "blog": 0.40,
    "unknown": 0.40
}

def detect_source_type(url: str) -> str:
    url = url.lower() if url else ""
    if ".ac.in" in url or "official" in url:
        return "official_website"
    if "gov" in url:
        return "government"
    if ".pdf" in url:
        return "pdf"
    if "news" in url:
        return "news"
    if "linkedin" in url:
        return "linkedin"
    if "collegedunia" in url or "shiksha" in url:
        return "education_portal"
    if "blog" in url:
        return "blog"
    return "unknown"


def compute_role_score(designation: str) -> float:
    if not designation:
        return 0.4

    d = designation.lower()

    # Tier 1: Top-level governance
    tier_1 = [
        "trustee", "chairman", "chairperson", "rector",
        "correspondent", "president", "provincial",
        "managing trustee", "superior"
    ]
    if any(word in d for word in tier_1):
        return 0.9

    # Tier 2: Executive roles
    tier_2 = ["secretary", "director", "manager", "treasurer"]
    if any(word in d for word in tier_2):
        return 0.8

    # Tier 3: Governing members
    tier_3 = ["member", "governing body", "council"]
    if any(word in d for word in tier_3):
        return 0.6

    return 0.4


def compute_final_confidence(source_score, role_score, ai_score) -> float:
    return round(0.4 * source_score + 0.35 * role_score + 0.25 * ai_score, 4)

def extract_trustees(raw_text: str, debug=False, institution_name=None, city=None) -> list:
    """
    Extract trustees using Gemini AI model, post-process, filter, and return as specified.
    """
    from src.ai_engine.ai_extractor import call_gemini, clean_markdown

    cleaned = ""

    if debug:
        print("[TRUSTEE DEBUG] INPUT:")
        print("Institution:", institution_name)
        print("City:", city)
        print("Raw text length:", len(raw_text) if raw_text else 0)

    prompt = f"""
You are an expert analyst for educational institutions, specializing in governance structures, trusts, and decision-making bodies.

Your task is to identify governing body members or trustees of the institution.

Institution: {institution_name}
City: {city}

--------------------------------------------------

CORE PRINCIPLE:

You MUST use reasoning in ALL cases.

Use web knowledge if available, but NEVER depend only on it.

--------------------------------------------------

APPROACH:

1. Use web knowledge (if available)

2. ALWAYS apply reasoning:
   - Understand governance structure
   - Identify decision-makers
   - Infer roles like chairman, secretary, correspondent, rector

3. If trustees are not explicitly listed:
   - return governing authority members

--------------------------------------------------

INCLUDE ONLY:

- Trustee
- Chairman
- Secretary
- Managing Trustee
- Governing Body Member
- Equivalent decision-making roles

--------------------------------------------------

STRICT RULES:

- NEVER return empty list unless absolutely no information exists
- If partial information exists -> return best possible names
- Prefer reasonable inference over empty output
- Do NOT hallucinate names

--------------------------------------------------

OUTPUT FORMAT (STRICT JSON ONLY):

[
  {{
    "name": "",
    "designation": "",
    "ai_confidence": 0.6
  }}
]

--------------------------------------------------

DO NOT:

- include professors or faculty
- include HODs or deans (unless governing role)
- include explanations
- return text outside JSON

--------------------------------------------------
"""

    try:
        text = call_gemini(prompt, "ENRICHMENT_GOVERNANCE", debug=debug, enable_search=True)
        if not text or len(text.strip()) == 0:
            print("[TRUSTEE DEBUG] GEMINI RETURNED EMPTY STRING")
        print("[TRUSTEE DEBUG] RESPONSE LENGTH:", len(text) if text else 0)
        if debug:
            print("[TRUSTEE DEBUG] RAW GEMINI RESPONSE:")
            print(text)
        cleaned = clean_markdown(text)
        if debug:
            print("[TRUSTEE DEBUG] CLEANED RESPONSE:")
            print(cleaned)
        print("[TRUSTEE DEBUG] ATTEMPTING JSON LOAD...")
        try:
            trustees = json.loads(cleaned)
        except Exception:
            print("[TRUSTEE DEBUG] JSON LOAD FAILED — TRYING FALLBACK")

            import re
            match = re.search(r'\[.*\]', cleaned, re.DOTALL)

            if match:
                try:
                    trustees = json.loads(match.group(0))
                    print("[TRUSTEE DEBUG] FALLBACK JSON SUCCESS")
                except Exception:
                    print("[TRUSTEE DEBUG] FALLBACK FAILED")
                    trustees = []
            else:
                print("[TRUSTEE DEBUG] NO JSON ARRAY FOUND")
                trustees = []
        if debug:
            print("[TRUSTEE DEBUG] PARSED JSON:")
            print(trustees)
        if not isinstance(trustees, list):
            return []
    except Exception as e:
        if debug:
            print("[TRUSTEE ERROR] JSON parsing failed")
            print("Cleaned text:", cleaned)
            print(f"[TRUSTEE AI ERROR] {str(e)}")
        return []

    source_type = detect_source_type(raw_text or "")
    source_score = SOURCE_MAP.get(source_type, 0.4)

    results = []
    for t in trustees:
        if not isinstance(t, dict):
            continue

        name = t.get("name")
        designation = t.get("designation")

        if not isinstance(name, str) or not name.strip():
            continue
        if not isinstance(designation, str) or not designation.strip():
            continue

        try:
            ai_confidence = float(t.get("ai_confidence", 0.0))
        except (TypeError, ValueError):
            ai_confidence = 0.0

        ai_confidence = max(0.0, min(ai_confidence, 1.0))
        role_score = compute_role_score(designation)
        confidence_score = compute_final_confidence(source_score, role_score, ai_confidence)

        results.append({
            "name": name.strip(),
            "designation": designation.strip(),
            "confidence_score": round(confidence_score, 4),
            "confidence_breakdown": {
                "source": source_score,
                "role": role_score,
                "ai": ai_confidence
            },
            "source_type": source_type
        })

    print("[TRUSTEE DEBUG] PRE-FILTER RESULTS:")
    for r in results:
        print(r)

    filtered = []
    for c in results:
        if c["confidence_score"] >= 0.3:
            filtered.append(c)
        else:
            print("[TRUSTEE DEBUG] REMOVED LOW CONFIDENCE:", c)
    filtered.sort(key=lambda x: x["confidence_score"], reverse=True)

    if debug:
        print("[TRUSTEE DEBUG] FINAL FILTERED RESULT:")
        print(filtered)
        print(f"[TRUSTEE FILTERED] {filtered[:5]}")

    return filtered[:5]
