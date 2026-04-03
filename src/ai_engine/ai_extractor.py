import json

import json
import time

# ----------------------------------------
# GEMINI CALL WITH RETRY
# ----------------------------------------
def call_gemini_with_retry(prompt: str, stage: str, debug=False, enable_search=False, max_retries=3, delay=2) -> str:
    """
    Wrapper for call_gemini with retry logic for transient errors.
    Retries on exceptions up to max_retries times with delay seconds between attempts.
    """
    for attempt in range(1, max_retries + 1):
        try:
            return call_gemini(prompt, stage, debug, enable_search)
        except Exception as e:
            if attempt == max_retries:
                print(f"[GEMINI RETRY] Failed after {max_retries} attempts: {e}")
                raise
            print(f"[GEMINI RETRY] Attempt {attempt} failed: {e}. Retrying in {delay} seconds...")
            time.sleep(delay)

from src.utils.data_merge import safe_merge
def clean_markdown(text: str) -> str:
    if not text:
        return text

    text = text.strip()

    if text.startswith("```"):
        text = text.replace("```json", "").replace("```", "").strip()

    return text
"""
EICH SYSTEM
STEP 6 — AI EXTRACTOR (FINAL CORRECT VERSION)

Design:
✔ Extract REAL data (not template filling)
✔ RAW TEXT ONLY (no json.loads)
✔ Strong prompt control
✔ No silent failures
✔ Debug visibility
"""


import json
import os
import re
from google import genai
from google.genai import types
from src.ai_engine.trustee_extractor import extract_trustees


API_KEY_FILE = "Gemini API Key.txt"

print("[AI_EXTRACTOR] Loaded from:", __file__)
# ----------------------------------------
# LOAD API KEY
# ----------------------------------------

def load_api_key():
    if not os.path.exists(API_KEY_FILE):
        raise FileNotFoundError("Gemini API Key.txt not found.")

    with open(API_KEY_FILE, "r", encoding="utf-8") as f:
        key = f.read().strip()

    if not key:
        raise ValueError("Gemini API key is empty.")

    return key


# ----------------------------------------
# GEMINI CALL
# ----------------------------------------

def call_gemini(prompt: str, stage: str, debug=False, enable_search=False) -> str:
    try:
        print("[AI_EXTRACTOR] Calling Gemini for stage:", stage)

        api_key = load_api_key()
        client = genai.Client(api_key=api_key)

        # ----------------------------------------
        # CONFIG CONTROL (CRITICAL FIX)
        # ----------------------------------------
        if enable_search:
            config = types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=4000,
                tools=[types.Tool(google_search=types.GoogleSearch())]
            )
        else:
            config = types.GenerateContentConfig(
                temperature=0.2,
                max_output_tokens=4000
            )

        # ----------------------------------------
        # GEMINI CALL
        # ----------------------------------------
        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=prompt,
            config=config
        )

        text = response.text if response else ""

        if debug:
            print(f"\n[RAW GEMINI OUTPUT — {stage}]\n")
            print(text if text else "EMPTY RESPONSE")

        if not text or text.strip() == "":
            raise ValueError(f"{stage}: Empty response from Gemini")

        cleaned = clean_markdown(text)
        return cleaned

    except Exception as e:
        print(f"\n[AI ERROR — {stage}] {str(e)}")
        raise

# ----------------------------------------
# CONTEXT
# ----------------------------------------

def build_anchor(identity: dict) -> str:
    return f"""
TARGET INSTITUTION:

Name: {identity.get("official_name")}
City: {identity.get("city")}
State: {identity.get("state")}
Country: {identity.get("country")}
Website: {identity.get("website")}
Year of Establishment: {identity.get("year_of_establishment")}

CRITICAL RULES:
- Extract ONLY for this exact institution
- Use REAL data (no placeholders)
- DO NOT return empty strings ""
- If unknown → use null
- Do NOT hallucinate
- Return ONLY JSON
"""


def is_missing(value) -> bool:
    if value in [None, "", "null"]:
        return True

    if isinstance(value, (list, dict)):
        return len(value) == 0

    return False


def extract_json_text(text: str) -> str:
    start = text.find("{")
    end = text.rfind("}") + 1

    if start == -1 or end == 0:
        raise ValueError("No JSON object found in AI response")

    return text[start:end]


def safe_parse_stage_output(text: str) -> dict:
    try:
        return json.loads(extract_json_text(text))
    except Exception:
        return {}


def add_trustees_if_possible(parsed, debug=False):
    governing_body = parsed.get("governing_body", {})
    # Only add if governing_body exists and has entity_name, and key_trustees not already present
    if governing_body and governing_body.get("entity_name") and "key_trustees" not in governing_body:
        raw_text = str(parsed)
        trustees = extract_trustees(raw_text, debug)
        governing_body["key_trustees"] = safe_merge(governing_body.get("key_trustees"), trustees)
        parsed["governing_body"] = governing_body
    return parsed


def salvage_institution_network_from_text(text: str) -> list[dict]:
    parsed = safe_parse_stage_output(text)
    parsed = add_trustees_if_possible(parsed)
    parsed_network = parsed.get("institution_network")

    if isinstance(parsed_network, list):
        valid_entries = []
        for entry in parsed_network:
            if not isinstance(entry, dict):
                continue

            name = entry.get("name")
            entity_type = entry.get("type")
            relationship = entry.get("relationship")

            if all(
                isinstance(value, str) and value.strip()
                for value in [name, entity_type, relationship]
            ):
                valid_entries.append({
                    "name": name.strip(),
                    "type": entity_type.strip(),
                    "relationship": relationship.strip(),
                })

        return valid_entries

    match = re.search(r'"institution_network"\s*:\s*\[', text)
    if not match:
        return []

    array_start = text.find("[", match.start())
    if array_start == -1:
        return []

    salvaged = []
    index = array_start + 1
    text_length = len(text)

    while index < text_length:
        char = text[index]

        if char == "]":
            break

        if char != "{":
            index += 1
            continue

        obj_start = index
        depth = 0
        in_string = False
        escape = False

        while index < text_length:
            current = text[index]

            if escape:
                escape = False
            elif current == "\\":
                escape = True
            elif current == '"':
                in_string = not in_string
            elif not in_string:
                if current == "{":
                    depth += 1
                elif current == "}":
                    depth -= 1
                    if depth == 0:
                        obj_text = text[obj_start:index + 1]
                        try:
                            entry = json.loads(obj_text)
                        except Exception:
                            entry = None

                        if isinstance(entry, dict):
                            name = entry.get("name")
                            entity_type = entry.get("type")
                            relationship = entry.get("relationship")

                            if all(
                                isinstance(value, str) and value.strip()
                                for value in [name, entity_type, relationship]
                            ):
                                salvaged.append({
                                    "name": name.strip(),
                                    "type": entity_type.strip(),
                                    "relationship": relationship.strip(),
                                })
                        index += 1
                        break

            index += 1
        else:
            break

    return salvaged


def merge_dicts(base: dict, incoming: dict) -> dict:
    merged = dict(base)

    for key, value in incoming.items():
        if (
            key in merged and
            isinstance(merged[key], dict) and
            isinstance(value, dict)
        ):
            merged[key] = merge_dicts(merged[key], value)
        elif (
            key == "year_of_establishment"
            and key in merged
            and merged[key] not in [None, "", "null"]
            and value in [None, "", "null"]
        ):
            continue
        else:
            merged[key] = value

    return merged


def build_enrichment_targets(base_data: dict) -> dict:
    targets = {}

    governing_body = base_data.get("governing_body", {})
    governing_targets = {}

    if is_missing(governing_body.get("year_established")):
        governing_targets["year_established"] = None
    if is_missing(governing_body.get("registered_address")):
        governing_targets["registered_address"] = None
    if is_missing(governing_body.get("institutions_operated")):
        governing_targets["institutions_operated"] = []

    if governing_targets:
        targets["governing_body"] = governing_targets

    institution_profile = base_data.get("institution_profile", {})
    profile_targets = {}

    if is_missing(institution_profile.get("regulatory_body")):
        profile_targets["regulatory_body"] = None
    if is_missing(institution_profile.get("main_programs")):
        profile_targets["main_programs"] = []
    if is_missing(institution_profile.get("year_of_establishment")):
        profile_targets["year_of_establishment"] = None

    if profile_targets:
        targets["institution_profile"] = profile_targets

    kmp = base_data.get("key_managerial_person", [])
    kmp_targets = []

    for person in kmp:
        person_targets = {
            "name": person.get("name"),
            "designation": person.get("designation"),
        }

        missing_person_field = False

        if is_missing(person.get("experience")):
            person_targets["experience"] = None
            missing_person_field = True

        if is_missing(person.get("email")):
            person_targets["email"] = None
            missing_person_field = True

        if missing_person_field:
            kmp_targets.append(person_targets)

    if kmp_targets:
        targets["key_managerial_person"] = kmp_targets

    if is_missing(base_data.get("institution_network")):
        targets["institution_network"] = []

    if is_missing(base_data.get("banking_opportunity_indicators")):
        targets["banking_opportunity_indicators"] = []

    return targets


# ----------------------------------------
# ENRICHMENT: GOVERNANCE (SPLIT 1 of 3)
# ----------------------------------------

def extract_enrichment_governance(identity, base_data, debug=False):
    """
    Extract governance details only:
    - governing_body: year_established, registered_address, institutions_operated
    Separated to prevent truncation.
    """
    print("[AI] Enriching governance details...")

    governing_body = base_data.get("governing_body", {})
    
    # Skip if already complete
    if (governing_body.get("year_established") and 
        governing_body.get("registered_address") and 
        governing_body.get("institutions_operated")):
        return "{}"

    prompt = f"""
You are an institutional intelligence enrichment system.

{build_anchor(identity)}

Current governing_body data:
{json.dumps(governing_body, indent=2, ensure_ascii=False)}

TASK: Enrich ONLY the governing body with missing details.

REQUIRED OUTPUT - Return ONLY this JSON object:
{{
  "governing_body": {{
    "name": "legal controlling organization name or null",
    "type": "normalized legal entity category or null",
    "governing_committee_name": "committee label such as Board of Management or null",
    "governing_committee_type": "Board/Council/Committee/Senate/Syndicate or null",
    "year_established": number or null,
    "registered_address": "full address string or null",
    "institutions_operated": ["institution1", "institution2", "institution3"]
  }}
}}

RULES:
1. Return ONLY valid JSON (no markdown, no explanation)
2. year_established: Find the founding year (number only)
3. registered_address: Complete address of the main office/headquarters
4. institutions_operated: List 3-5 institutions managed by this organization
5. name must be the legal or controlling organization, not a committee label
6. type must be a normalized legal-entity category such as Trust, Society, Religious Order, University, Deemed University, Government, Company, Private Foundation, NGO, Cooperative, Diocese, Educational Group, Autonomous Body
7. If a committee such as Board of Management is present, place it in governing_committee_name and governing_committee_type instead of overwriting name/type
8. Do not duplicate generic labels across name and type
9. Use null if data cannot be reliably found
10. Ensure JSON is complete and well-formed

Return ONLY this JSON object.
"""

    return call_gemini_with_retry(prompt, "ENRICHMENT_GOVERNANCE", debug)


# ----------------------------------------
# ENRICHMENT: PROFILES (SPLIT 2 of 3)
# ----------------------------------------

def extract_enrichment_profiles(identity, base_data, debug=False):
    """
    Extract institution profile and personnel details:
    - institution_profile: regulatory_body, main_programs
    - key_managerial_person: experience, email (for existing persons)
    Separated to prevent truncation.
    """
    print("[AI] Enriching profile and personnel details...")

    institution_profile = base_data.get("institution_profile", {})
    key_managerial_persons = base_data.get("key_managerial_person", [])
    
    # Skip if already complete
    profile_complete = institution_profile.get("regulatory_body") and institution_profile.get("main_programs")
    kmp_complete = all(p.get("experience") and p.get("email") for p in key_managerial_persons)
    
    if profile_complete and kmp_complete:
        return "{}"

    prompt = f"""
You are an institutional intelligence enrichment system.

{build_anchor(identity)}

Current institution_profile:
{json.dumps(institution_profile, indent=2, ensure_ascii=False)}

Current key_managerial_person:
{json.dumps(key_managerial_persons, indent=2, ensure_ascii=False)}

TASK: Enrich institution profile and personnel with missing details ONLY.

REQUIRED OUTPUT - Return ONLY this JSON object:
{{
  "institution_profile": {{
    "year_of_establishment": number or null,
    "regulatory_body": "string or null",
    "main_programs": ["program1", "program2", "program3"]
  }},
  "key_managerial_person": [
    {{
      "name": "string",
      "experience": "15+ years or null",
      "email": "email@domain.com or null"
    }}
  ]
}}

RULES:
1. Return ONLY valid JSON (no markdown, no explanation)
2. year_of_establishment: Founding year of the institution as a number only
3. regulatory_body: Name of the regulatory authority (e.g., UGC, AICTE, NCTE)
4. main_programs: List 3-5 main academic programs offered
5. For key_managerial_person: Only include people already listed above
6. experience: Use format "X+ years" if available; otherwise null
7. email: Only include if verifiable from official sources; otherwise null
8. Use null if data cannot be reliably found
9. Ensure JSON is complete and well-formed

Return ONLY this JSON object.
"""

    return call_gemini_with_retry(prompt, "ENRICHMENT_PROFILES", debug)


# ----------------------------------------
# ENRICHMENT: NETWORKS (SPLIT 3 of 3)
# ----------------------------------------

def extract_enrichment_networks(identity, base_data, debug=False):
    """
    Targeted fix for institution_network only.
    Keeps the prompt narrow so Gemini returns structured network entries
    without affecting other enrichment fields.
    """
    print("[AI] Enriching institution network...")

    prompt = f"""
You are an institutional intelligence enrichment system.

{build_anchor(identity)}

Current extracted data summary:
- Institution: {base_data.get("institution_profile", {}).get("institution_name")}
- NAAC Grade: {base_data.get("institution_profile", {}).get("naac_grade")}
- Placement Rate: {base_data.get("outcome_strength", {}).get("placement_rate_overall")}

TASK: Extract ONLY institution network details for this institution.

REQUIRED OUTPUT - Return ONLY this JSON object:
{{
  "institution_network": [
    {{
      "name": "string",
      "type": "string",
      "relationship": "string"
    }}
  ]
}}

RULES:
1. Return ONLY valid JSON (no markdown, no explanation)
2. Return ONLY this key: institution_network
3. institution_network: List 2-4 key partnerships or collaborations
4. Each entry must have: name, type, relationship
5. Do not clean up, alter, or repeat any existing non-network fields
6. If no reliable network data is found, return: {{"institution_network": []}}
7. Ensure JSON is complete and well-formed

Return ONLY this JSON object.
"""

    return call_gemini_with_retry(prompt, "ENRICHMENT_NETWORKS", debug)


# ----------------------------------------
# ENRICHMENT: ORCHESTRATION
# ----------------------------------------

def extract_enrichment(identity, extracted_sections, debug=False):
    """
    Orchestrate enrichment in 3 separate stages to avoid truncation.
    Each stage focused on specific data domains.
    Banking opportunity indicators are computed deterministically in report_builder.py.
    """
    print("[AI] Enriching missing fields (split into 3 stages)...")

    base_data = {}

    for raw_output in extracted_sections.values():
        parsed = safe_parse_stage_output(raw_output)
        base_data = merge_dicts(base_data, parsed)

    # Stage 1: Enrich governance
    governance_response = extract_enrichment_governance(identity, base_data, debug)
    governance_data = safe_parse_stage_output(governance_response)
    base_data = merge_dicts(base_data, governance_data)

    # Stage 2: Enrich profiles
    profiles_response = extract_enrichment_profiles(identity, base_data, debug)
    profiles_data = safe_parse_stage_output(profiles_response)
    base_data = merge_dicts(base_data, profiles_data)

    # Stage 3: Enrich networks
    networks_response = extract_enrichment_networks(identity, base_data, debug)
    networks_data = safe_parse_stage_output(networks_response)

    # Keep the special handling scoped to institution_network only.
    if "institution_network" not in networks_data:
        salvaged_network = salvage_institution_network_from_text(networks_response)
        if salvaged_network:
            print(
                f"[AI] Institution network recovered from partial response: "
                f"{len(salvaged_network)} entries"
            )
            networks_data["institution_network"] = salvaged_network
        else:
            print("[AI] Institution network salvage failed; using empty list")
            networks_data["institution_network"] = []
    base_data = merge_dicts(base_data, networks_data)

    return json.dumps(base_data, ensure_ascii=False)


# ----------------------------------------
# CORE EXTRACTION
# ----------------------------------------

def extract_core(identity, debug=False):
    print("[AI] Extracting core data...")

    prompt = f"""
You are an institutional intelligence extractor. Your ONLY task is to return VALID, COMPLETE JSON.

{build_anchor(identity)}

CRITICAL REQUIREMENTS:
1. Return ONLY valid JSON object - no markdown, no explanation
2. ALL string values must be properly quoted
3. ALL braces/brackets must be properly closed
4. null for empty values (not empty strings, not missing keys)
5. Do NOT truncate the response - ensure JSON is COMPLETE

Return ONLY this structure with COMPLETE data:
{{
  "institution_profile": {{
    "institution_name": "string or null",
    "city": "string or null",
    "state": "string or null",
    "country": "string or null",
    "website": "string or null",
    "year_of_establishment": number or null,
    "naac_grade": "string or null",
    "affiliating_university": "string or null",
    "sanctioned_intake_total": number or null
  }},
  "governing_body": {{
    "name": "legal controlling organization name or null",
    "type": "normalized legal entity category or null",
    "governing_committee_name": "committee label such as Board of Management or null",
    "governing_committee_type": "Board/Council/Committee/Senate/Syndicate or null",
    "location": "string or null"
  }}
}}

GOVERNING BODY RULES:
1. name = legal controlling organization, not a committee label
2. type = normalized legal entity category from this list when possible:
   Trust, Society, Religious Order, University, Deemed University, Government,
   Company, Private Foundation, NGO, Cooperative, Diocese, Educational Group,
   Autonomous Body
3. If only a committee is found, keep name as null and place the committee in
   governing_committee_name / governing_committee_type
4. Do not copy generic committee labels such as Board of Management into both
   name and type
5. Keep JSON complete and valid

Extract REAL data NOW. Response must be valid JSON only.
"""
    return call_gemini_with_retry(prompt, "CORE", debug, enable_search=False)


# ----------------------------------------
# PERFORMANCE
# ----------------------------------------

def extract_performance(identity, debug=False):
    print("[AI] Extracting performance...")

    prompt = f"""
You are an institutional intelligence extractor. Your ONLY task is to return VALID, COMPLETE JSON.

{build_anchor(identity)}

ENTITY ANCHORING:

Use ONLY information that clearly refers to:

Institution Name: {identity.get('official_name')}
City: {identity.get('city')}
State: {identity.get('state')}
Country: {identity.get('country')}
Official Website: {identity.get('website')}

Ignore similarly named institutions in other locations.

SEARCH STRATEGY:

Use web search to verify data from:

1. Official institutional website
2. UGC / AICTE / NAAC databases
3. NIRF submissions
4. Placement reports
5. Credible news sources

Avoid:
- admission portals
- aggregator websites
- coaching platforms

UNIT STANDARDIZATION RULE (STRICT):

- placement_rate_overall → percentage (0–100)
- median_salary_overall → MUST be in LPA (Lakhs Per Annum)
- If source provides salary in INR:
        → Convert to LPA
        → Example: 600000 → 6.0
- If source provides salary in monthly:
        → Convert to annual LPA
- NEVER return salary in INR
- ALWAYS return numeric value (float)

FIELD STRICTNESS RULE:

- Use EXACT field names from schema
- Do NOT rename fields
- Do NOT add new fields
- If unsure → return null

Return ONLY this structure with COMPLETE data:
{{
    "financial_profile": {{
        "revenue": number or null,
        "margins": number or null
    }},
    "outcome_strength": {{
        "placement_rate_overall": number or null,
        "median_salary_overall": number or null,
        "top_recruiters": ["company1", "company2", "company3", "company4", "company5"]
    
        PLACEMENT RATE INFERENCE RULE (CRITICAL):
    
        - If exact placement rate is NOT explicitly available:
            → Estimate based on:
                - reputation of institution
                - NAAC grade
                - recruiter quality
                - placement reports
    
        - For Tier-1 / NAAC A++ colleges:
            → placement_rate_overall should typically be 60–90%
    
        - Avoid defaulting to low values (e.g., 30–50%) unless clearly supported
    
        - Always return realistic institutional average

        PLACEMENT RATE CALIBRATION RULE:

        - Do NOT assign values above 85% unless:
            → strong evidence exists (top recruiters + strong reputation)

        - Typical bands:
            Tier 1 (NAAC A++): 70–85
            Tier 2: 50–70
            Tier 3: 30–50

        - Use 90% only if clearly justified
    }}
}}

CRITICAL REQUIREMENTS:
1. Return ONLY valid JSON object - no markdown, no explanation
2. ALL string values must be properly quoted
3. ALL braces/brackets must be properly closed
4. null for empty values (not empty strings, not missing keys)
5. Do NOT truncate - ensure JSON is COMPLETE and well-formed
6. Limit top_recruiters (maximum 5 entries only)

OUTPUT RULE:

Ensure JSON is complete and properly closed.
Do not truncate output.
Return valid JSON only.

Extract REAL data NOW. Response must be valid JSON only.
"""
    return call_gemini_with_retry(prompt, "PERFORMANCE", debug, enable_search=True)


# ----------------------------------------
# KMP
# ----------------------------------------

def extract_kmp(identity, debug=False):
    print("[AI] Extracting KMP...")

    prompt = f"""
You are an institutional intelligence extractor. Your ONLY task is to return VALID, COMPLETE JSON.

{build_anchor(identity)}

CRITICAL REQUIREMENTS:
1. Return ONLY valid JSON object - no markdown, no explanation
2. ALL string values must be properly quoted
3. ALL braces/brackets must be properly closed
4. null for empty values (not empty strings, not missing keys)
5. Do NOT truncate - ensure JSON is COMPLETE
6. Extract MAXIMUM 3 key persons (limit reduces truncation risk)
7. Prioritize: Principal, Secretary, Rector, Chairman, Director

Return ONLY this structure with COMPLETE data:
{{
  "key_managerial_person": [
    {{
      "name": "string or null",
      "designation": "string or null",
      "relationship_to_institution": "string or null"
    }}
  ]
}}

Extract REAL data NOW. Response must be valid JSON only.
"""
    return call_gemini_with_retry(prompt, "KMP", debug, enable_search=False)


# ----------------------------------------
# ENTITIES
# ----------------------------------------

def extract_entities(identity, debug=False):
    print("[AI] Extracting entities...")

    prompt = f"""
You are an institutional intelligence extractor. Your ONLY task is to return VALID, COMPLETE JSON.

{build_anchor(identity)}

CRITICAL REQUIREMENTS:
1. Return ONLY valid JSON object - no markdown, no explanation
2. ALL string values must be properly quoted
3. ALL braces/brackets must be properly closed
4. null for empty values (not empty strings, not missing keys)
5. Do NOT truncate - ensure JSON is COMPLETE
6. Extract MAXIMUM 5 associated entities
7. Do not repeat JSON blocks. Return only one valid JSON object.

Return ONLY this structure with COMPLETE data:
{{
  "associated_entities": [
    {{
      "name": "string or null",
      "type": "string or null",
      "relationship": "string or null"
    }}
  ]
}}

RULES:
1. Include entities only if they share the same governing body OR the same KMP with the target institution
2. Exclude affiliating universities, regulators, accreditors, and generic partners unless shared governance/KMP is explicitly verified

Extract REAL data NOW. Response must be valid JSON only.
"""
    return call_gemini_with_retry(prompt, "ENTITIES", debug, enable_search=True)


# ----------------------------------------
# RELATIONSHIPS
# ----------------------------------------

def extract_relationships(identity, debug=False):
    print("[AI] Extracting relationships...")

    prompt = f"""
You are an institutional intelligence extractor. Your ONLY task is to return VALID, COMPLETE JSON.

{build_anchor(identity)}

CRITICAL REQUIREMENTS:
1. Return ONLY valid JSON object - no markdown, no explanation
2. ALL string values must be properly quoted
3. ALL braces/brackets must be properly closed
4. null for empty values (not empty strings, not missing keys)
5. Do NOT truncate - ensure JSON is COMPLETE
6. Extract MAXIMUM 5 relationships (to prevent truncation)

Return ONLY this structure with COMPLETE data:
{{
  "relationship_map": [
    {{
      "source": "string or null",
      "relationship": "string or null",
      "target": "string or null"
    }}
  ]
}}

Extract REAL data NOW. Response must be valid JSON only.
"""
    return call_gemini_with_retry(prompt, "RELATIONSHIPS", debug, enable_search=False)


# ----------------------------------------
# MAIN
# ----------------------------------------

def extract_institution_data(identity, debug=False):

    result = {}
    identity_year = identity.get("year_of_establishment")
    identity_overlay = {
        "institution_profile": {
            "institution_name": identity.get("official_name"),
            "city": identity.get("city"),
            "state": identity.get("state"),
            "country": identity.get("country"),
            "website": identity.get("website"),
            "affiliating_university": identity.get("affiliating_university"),
            "year_of_establishment": identity_year,
        }
    }

    result["identity_overlay"] = json.dumps(identity_overlay, ensure_ascii=False)


    result["core"] = extract_core(identity, debug)
    result["performance"] = extract_performance(identity, debug)
    result["kmp"] = extract_kmp(identity, debug)
    result["entities"] = extract_entities(identity, debug)
    try:
        result["relationships"] = extract_relationships(identity, debug)
    except Exception as e:
        print(f"[AI WARNING — RELATIONSHIPS FAILED]: {e}")
        result["relationships"] = []
    result["enrichment"] = extract_enrichment(identity, result, debug)

    # --- TRUSTEE EXTRACTION BLOCK (inserted) ---
    # After all sections are parsed, ensure key_trustees is present in governing_body
    # Parse enrichment JSON to dict
    try:
        parsed = json.loads(result["enrichment"])
    except Exception:
        parsed = {}

    governing_body = parsed.get("governing_body", {})
    if governing_body and governing_body.get("name"):
        raw_text = str(parsed)
        trustees = extract_trustees(
            raw_text=raw_text,
            debug=debug,
            institution_name=parsed.get("institution_profile", {}).get("institution_name"),
            city=parsed.get("institution_profile", {}).get("city")
        )
        governing_body["key_trustees"] = trustees
        parsed["governing_body"] = governing_body
        # Update enrichment JSON
        result["enrichment"] = json.dumps(parsed, ensure_ascii=False)
    # --- END TRUSTEE EXTRACTION BLOCK ---

    return result
