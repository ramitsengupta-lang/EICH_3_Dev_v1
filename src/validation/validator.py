"""
EICH SYSTEM — VALIDATOR (IDEMPOTENT VERSION)

Principles:
✔ Never override valid existing values
✔ Only fill missing data
✔ No rounding / no artificial transformation
✔ No max/min distortion
✔ Idempotent behavior
"""

from src.utils.associated_entity_matcher import (
    derive_confidence_tier,
    filter_associated_entities,
    has_strong_source_type,
    normalize_org_name,
)
from src.utils.governing_body_normalizer import normalize_governing_body


# ----------------------------------------
# SAFE MERGE (NON-DESTRUCTIVE)
# ----------------------------------------

def safe_merge(old_data, new_data):
    if not isinstance(old_data, dict):
        return new_data
    if not isinstance(new_data, dict):
        return old_data

    merged = dict(old_data)

    for key, new_value in new_data.items():
        old_value = merged.get(key)

        if isinstance(old_value, dict) and isinstance(new_value, dict):
            merged[key] = safe_merge(old_value, new_value)

        elif isinstance(old_value, list) and isinstance(new_value, list):
            merged[key] = old_value if old_value else new_value

        else:
            # ONLY fill missing — NEVER override
            if old_value in [None, "", [], {}]:
                merged[key] = new_value
            else:
                merged[key] = old_value

    return merged


# ----------------------------------------
# SAFE NUMERIC (NON-DESTRUCTIVE)
# ----------------------------------------

def safe_numeric(value):
    """Convert safely without altering meaning."""
    if value in [None, "", "null"]:
        return None

    try:
        return float(value)
    except:
        return value  # RETURN ORIGINAL (no destruction)


# ----------------------------------------
# ENSURE STRUCTURE
# ----------------------------------------

def ensure_dict(data, key):
    if key not in data or not isinstance(data[key], dict):
        data[key] = {}
    return data[key]


def ensure_list(data, key):
    if key not in data or not isinstance(data[key], list):
        data[key] = []
    return data[key]


# ----------------------------------------
# INSTITUTION PROFILE
# ----------------------------------------

def validate_institution_profile(data):

    profile = ensure_dict(data, "institution_profile")

    # Fill only if missing
    profile.setdefault("country", "India")

    if profile.get("year_of_establishment") is None:
        profile["year_of_establishment"] = safe_numeric(
            profile.get("year_established")
        )

    if profile.get("sanctioned_intake_total") is None:
        profile["sanctioned_intake_total"] = safe_numeric(
            profile.get("sanctioned_intake_total")
        )

    profile.pop("year_established", None)

    return profile


# ----------------------------------------
# FINANCIAL PROFILE
# ----------------------------------------

def validate_financial_profile(data):

    financial = ensure_dict(data, "financial_profile")

    if financial.get("revenue") is None:
        financial["revenue"] = safe_numeric(financial.get("revenue"))

    if financial.get("margins") is None:
        financial["margins"] = safe_numeric(financial.get("margins"))

    return financial


# ----------------------------------------
# GOVERNING BODY
# ----------------------------------------

def validate_governing_body(data):

    governing_body = ensure_dict(data, "governing_body")

    normalized, warnings = normalize_governing_body(governing_body)
    normalized["quality_warnings"] = warnings

    data["governing_body"] = normalized
    return normalized


# ----------------------------------------
# OUTCOME STRENGTH (CRITICAL FIX)
# ----------------------------------------

def validate_outcome_strength(data):

    outcome = ensure_dict(data, "outcome_strength")

    # Backward-compatible contract aliases for validated/report payloads.
    # Only fill missing contract keys and keep original scoring fields intact.
    if "placement_rate_percent" not in outcome:
        if "placement_rate_overall" in outcome:
            outcome["placement_rate_percent"] = outcome["placement_rate_overall"]

    if "median_salary_lpa" not in outcome:
        if "median_salary_overall" in outcome:
            outcome["median_salary_lpa"] = outcome["median_salary_overall"]

    # DO NOT overwrite if already exists
    if outcome.get("placement_rate_overall") is None:
        outcome["placement_rate_overall"] = safe_numeric(
            outcome.get("placement_rate_percent")
        )

    if outcome.get("median_salary_overall") is None:
        outcome["median_salary_overall"] = safe_numeric(
            outcome.get("median_salary_lpa")
        )

    # Safe conversion ONLY if already present
    if outcome.get("placement_rate_overall") is not None:
        outcome["placement_rate_overall"] = safe_numeric(
            outcome.get("placement_rate_overall")
        )

    if outcome.get("median_salary_overall") is not None:
        outcome["median_salary_overall"] = safe_numeric(
            outcome.get("median_salary_overall")
        )

    ensure_list(outcome, "top_recruiters")

    return outcome


# ----------------------------------------
# OPTIONAL SECTIONS
# ----------------------------------------

def validate_optional_sections(data):

    ensure_list(data, "key_managerial_person")
    ensure_list(data, "associated_entities")
    ensure_list(data, "associated_entities_fallback")
    ensure_list(data, "relationship_map")
    ensure_list(data, "institution_network")
    ensure_list(data, "banking_opportunity_indicators")

    return data


# ----------------------------------------
# ASSOCIATED ENTITIES (UNCHANGED LOGIC)
# ----------------------------------------

def validate_associated_entities(data):

    validated_entities = []
    fallback_entities = []

    governing_name = normalize_org_name(
        data.get("governing_body", {}).get("name")
    )

    for entity in filter_associated_entities(data):

        if not isinstance(entity, dict):
            continue

        name = entity.get("name")
        entity_type = entity.get("type")
        relationship = entity.get("relationship")

        if not all([name, entity_type, relationship]):
            continue

        confidence = entity.get("confidence_score", 0.5)

        cleaned = {
            "name": name.strip(),
            "type": entity_type.strip(),
            "relationship": relationship.strip(),
            "confidence_score": float(confidence),
            "confidence": float(confidence),
            "confidence_tier": derive_confidence_tier(float(confidence)),
            "source_type": str(entity.get("source_type", "unknown")).lower(),
            "evidence": entity.get("evidence", []) or []
        }

        entity_name = normalize_org_name(cleaned["name"])

        is_governing_entity = (
            governing_name
            and entity_name
            and governing_name == entity_name
        )

        is_validated = (
            is_governing_entity or
            (
                cleaned["confidence_score"] >= 0.7 and
                has_strong_source_type(cleaned["source_type"]) and
                cleaned["evidence"]
            )
        )

        cleaned["verification_needed"] = not is_validated

        if is_validated:
            validated_entities.append(cleaned)
        else:
            fallback_entities.append(cleaned)

    data["associated_entities"] = validated_entities
    data["associated_entities_fallback"] = fallback_entities

    return validated_entities


# ----------------------------------------
# CRITICAL FIELD CHECK
# ----------------------------------------

def validate_critical_fields(data):

    profile = data.get("institution_profile", {})

    if not profile.get("institution_name"):
        raise ValueError("Missing institution_name")

    if not profile.get("city"):
        raise ValueError("Missing city")

    if not profile.get("state"):
        raise ValueError("Missing state")

    return True


# ----------------------------------------
# MAIN VALIDATOR
# ----------------------------------------

def validate_data(data: dict, debug=False, old_validated=None):

    validate_institution_profile(data)
    validate_governing_body(data)
    validate_financial_profile(data)
    validate_outcome_strength(data)
    validate_optional_sections(data)
    validate_associated_entities(data)

    validate_critical_fields(data)

    if debug:
        print("\n[VALIDATOR OUTPUT]\n", data)

    if old_validated:
        return safe_merge(old_validated, data)

    return data
