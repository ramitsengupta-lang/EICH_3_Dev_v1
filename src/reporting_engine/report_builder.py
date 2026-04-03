from datetime import datetime
from typing import Dict, Any


# --------------------------------------------------
# RM USABILITY LAYER FOR KMP (PHASE 2)
# --------------------------------------------------
def filter_kmp_for_rm(kmp_list):
    HIGH_PRIORITY = ["Chairman", "Managing Trustee", "Trustee", "Secretary", "Director", "Principal"]
    MEDIUM_PRIORITY = ["Vice Principal", "Dean", "Administrator"]

    seen_names = set()
    filtered = []

    for person in kmp_list:
        name = person.get("name", "").strip()
        designation = person.get("designation", "")
        relationship = person.get("relationship_to_institution", "").lower()

        if not name or name.lower() in seen_names:
            continue

        seen_names.add(name.lower())

        score = 0
        role_tag = "Influencer"

        if any(role in designation for role in HIGH_PRIORITY):
            score += 3
            if "Trustee" in designation or "Chairman" in designation or "Secretary" in designation:
                role_tag = "Gatekeeper"
            elif "Director" in designation or "Principal" in designation:
                role_tag = "Decision Maker"

        elif any(role in designation for role in MEDIUM_PRIORITY):
            score += 2

        else:
            score += 1

        if "trust" in relationship or "society" in relationship:
            score += 2

        filtered.append({
            "name": name,
            "designation": designation,
            "experience": person.get("experience"),
            "email": person.get("email"),
            "rm_role": role_tag,
            "score": score
        })

    filtered.sort(key=lambda x: x["score"], reverse=True)
    return filtered[:5]


# --------------------------------------------------
# UTILITIES
# --------------------------------------------------
def clean(value, default="No data"):
    return default if value in [None, "", "null", "None"] else value


def safe(val, default="N/A"):
    return val if val not in [None, "", []] else default


def safe_num(val):
    return round(val, 2) if isinstance(val, (int, float)) else "N/A"


def normalize_associated_entities(entities):
    normalized = []

    for entity in entities or []:
        if not isinstance(entity, dict):
            continue
        evidence = entity.get("evidence")
        if isinstance(evidence, str):
            evidence = [evidence]
        elif not isinstance(evidence, list):
            evidence = []

        normalized.append({
            "name": safe(entity.get("name")),
            "type": safe(entity.get("type")),
            "relationship": safe(entity.get("relationship")),
            "confidence_score": entity.get("confidence_score", entity.get("confidence")),
            "confidence": entity.get("confidence_score", entity.get("confidence")),
            "confidence_tier": entity.get("confidence_tier"),
            "confidence_breakdown": entity.get("confidence_breakdown", {}),
            "source_type": safe(entity.get("source_type"), "unknown"),
            "evidence": evidence,
            "verification_needed": bool(entity.get("verification_needed")),
            "disclosure": entity.get("disclosure"),
        })

    return normalized


# --------------------------------------------------
# MAIN REPORT BUILDER
# --------------------------------------------------
def build_report(data, score_data, intelligence_data, debug=False):

    # -----------------------------
    # EXTRACT DATA
    # -----------------------------
    profile = data.get("institution_profile", {})
    outcome = data.get("outcome_strength", {})
    governance = data.get("governing_body", {})
    kmp = filter_kmp_for_rm(data.get("key_managerial_person", []))
    network = data.get("institution_network", [])
    associated_entities = normalize_associated_entities(data.get("associated_entities", []))
    associated_entities_fallback = normalize_associated_entities(
        data.get("associated_entities_fallback", [])
    )
    relationship_map = data.get("relationship_map", [])

    # -----------------------------
    # TRUSTEE DISPLAY LOGIC (FIXED)
    # -----------------------------
    key_trustees = governance.get("key_trustees", [])
    trustee_display = []

    if isinstance(key_trustees, list) and key_trustees:
        for trustee in key_trustees:
            name = trustee.get("name", "Unknown")
            designation = trustee.get("designation", "Trustee")
            conf = trustee.get("confidence_score")

            conf_pct = (
                f"{int(round(conf * 100))}%"
                if isinstance(conf, (int, float))
                else "-"
            )

            source_type = trustee.get("source_type", "unknown")

            trustee.setdefault("role", designation)

            trustee_display.append(
                f"{name} ({designation})\nConfidence: {conf_pct}\nSource: {source_type}"
            )
    else:
        trustee_display.append("No trustee data available")

    # -----------------------------
    # SCORES
    # -----------------------------
    final_score = safe_num(score_data.get("final_score"))
    rating = safe(score_data.get("rating"))
    F_score = safe_num(score_data.get("financial_strength_score"))
    O_score = safe_num(score_data.get("outcome_strength_score"))

    # -----------------------------
    # BANKING OPPORTUNITY INDICATORS (NEW)
    # -----------------------------
    banking_opportunity_indicators = intelligence_data.get("banking_opportunity_indicators", [])
    entry_strategy = intelligence_data.get("entry_strategy")
    narrative = intelligence_data.get("narrative")

    # -----------------------------
    # FINAL RETURN (CLEAN)
    # -----------------------------
    report = dict(data)
    report["banking_opportunity_indicators"] = banking_opportunity_indicators
    report["entry_strategy"] = entry_strategy
    report["narrative"] = narrative
    report["intelligence_disclosures"] = intelligence_data.get("disclosures", [])
    report["header"] = {
        "institution_name": safe(profile.get("institution_name")),
        "city": safe(profile.get("city")),
        "state": safe(profile.get("state")),
        "country": safe(profile.get("country")),
        "report_date": datetime.now().strftime("%Y-%m-%d"),
    }
    report["eich_score_summary"] = {
        "eich_score": final_score,
        "gatekeeper_status": None,
        "rating": rating,
        "financial_strength_score": F_score,
        "outcome_strength_score": O_score,
        "score_multipliers": {
            "accreditation_multiplier": score_data.get("accreditation_multiplier"),
            "institution_vintage_multiplier": score_data.get("vintage_multiplier"),
            "city_tier_multiplier": score_data.get("city_multiplier")
        },
        "score_explanation": score_data.get("score_explanation", []),
        "outcome_score_source": score_data.get("outcome_source"),
    }
    report["institution_profile"] = {
        **data.get("institution_profile", {}),
        "year_of_establishment": profile.get("year_of_establishment"),
        "naac_grade": safe(profile.get("naac_grade")),
        "regulatory_body": profile.get("regulatory_body"),
        "sanctioned_intake_total": profile.get("sanctioned_intake_total") or "Not reported",
        "main_programs": profile.get("main_programs", []),
        "affiliating_university": safe(profile.get("affiliating_university")),
        "website": safe(profile.get("website"))
    }
    
    # report["outcome_strength"] = dict(data.get("outcome_strength", {}))

    outcome = data.get("outcome_strength", {})

    # Ensure contract fields exist at report stage (final guard)
    if "placement_rate_percent" not in outcome and "placement_rate_overall" in outcome:
        outcome["placement_rate_percent"] = outcome["placement_rate_overall"]

    if "median_salary_lpa" not in outcome and "median_salary_overall" in outcome:
        outcome["median_salary_lpa"] = outcome["median_salary_overall"]

    report["outcome_strength"] = dict(outcome)
    
    report["financial_strength"] = {
        **data.get("financial_strength", {}),
        "model_used": safe(score_data.get("financial_model_used"))
    }
    report["governing_body"] = {
        **data.get("governing_body", {}),
        "entity_name": safe(governance.get("name")),
        "entity_type": safe(governance.get("type")),
        "year_established": governance.get("year_established"),
        "registered_address": governance.get("registered_address"),
        "institutions_operated": governance.get("institutions_operated", []),
        "key_trustees": key_trustees,
        "trustee_display": trustee_display
    }
    report["key_managerial_persons"] = kmp
    report["associated_entities"] = associated_entities
    report["associated_entities_fallback"] = associated_entities_fallback
    report["associated_entities_disclosure"] = (
        "Fallback entities remain visible for manual review but are excluded from the validated lead list."
        if associated_entities_fallback else None
    )
    report["relationship_map"] = relationship_map
    report["institution_network"] = [
        {
            "name": n.get("name"),
            "relationship": n.get("relationship")
        } for n in network
    ]
    return report
