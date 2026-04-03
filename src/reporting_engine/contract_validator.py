from __future__ import annotations

import sys


def _get_nested(data: dict, path: str):
    current = data
    for key in path.split("."):
        if not isinstance(current, dict) or key not in current:
            return False, None
        current = current[key]
    return True, current


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _marker(symbol: str, fallback: str) -> str:
    encoding = getattr(sys.stdout, "encoding", None) or "utf-8"
    try:
        symbol.encode(encoding)
        return symbol
    except UnicodeEncodeError:
        return fallback


def validate_contract(report_json: dict):
    errors = []
    warnings = []

    print("\n[CONTRACT CHECK]")

    if not isinstance(report_json, dict):
        print("❌ report_json → must be dict")
        errors.append("report_json")
        return errors, warnings

    critical_fields = [
        "header.institution_name",
        "header.city",
        "header.state",
        "eich_score_summary.eich_score",
        "eich_score_summary.rating",
        "eich_score_summary.score_multipliers.accreditation_multiplier",
        "eich_score_summary.score_multipliers.institution_vintage_multiplier",
        "eich_score_summary.score_multipliers.city_tier_multiplier",
        "outcome_strength.placement_rate_percent",
        "outcome_strength.median_salary_lpa",
        "governing_body.entity_name",
    ]

    warning_fields = [
        "eich_score_summary.score_explanation",
        "outcome_strength.top_recruiters",
        "header.country",
        "header.report_date",
        "outcome_strength.higher_studies_percent",
    ]


    structure_rules = [
        ("banking_opportunity_indicators", list),
        ("key_managerial_persons", list),
        ("associated_entities", list),
        ("institution_network", list),
        ("eich_score_summary", dict),
        ("outcome_strength", dict),
    ]

    for path, expected_type in structure_rules:
        exists, value = _get_nested(report_json, path)
        if not exists:
            print(f"{_marker('❌', '[ERROR]')} {path} -> missing")
            errors.append(path)
            continue
        if not isinstance(value, expected_type):
            print(f"{_marker('❌', '[ERROR]')} {path} -> must be {expected_type.__name__.upper()}")
            errors.append(path)
        else:
            print(f"{_marker('✔', '[OK]')} {path} -> OK")

    # governing_body.key_trustees is OPTIONAL: warning if missing, must be list if present
    exists, value = _get_nested(report_json, "governing_body.key_trustees")
    if not exists:
        print(f"{_marker('⚠', '[WARNING]')} governing_body.key_trustees -> missing (optional)")
        warnings.append("governing_body.key_trustees")
    elif not isinstance(value, list):
        print(f"{_marker('❌', '[ERROR]')} governing_body.key_trustees -> must be LIST")
        errors.append("governing_body.key_trustees")
    else:
        print(f"{_marker('✔', '[OK]')} governing_body.key_trustees -> OK")

    optional_list_fields = [
        "key_managerial_persons",
        "associated_entities_fallback",
        "institution_network",
    ]

    for path in optional_list_fields:
        exists, value = _get_nested(report_json, path)
        if not exists:
            print(f"{_marker('⚠', '[WARN]')} {path} -> missing")
            warnings.append(path)
        elif not isinstance(value, list):
            print(f"{_marker('❌', '[ERROR]')} {path} -> must be LIST")
            errors.append(path)
        else:
            print(f"{_marker('✔', '[OK]')} {path} -> OK")

    exists, value = _get_nested(report_json, "eich_score_summary.gatekeeper_status")
    if not exists:
        print(f"{_marker('⚠', '[WARN]')} eich_score_summary.gatekeeper_status -> missing (legacy optional)")
        warnings.append("eich_score_summary.gatekeeper_status")
    elif value in [None, ""]:
        print(f"{_marker('✔', '[OK]')} eich_score_summary.gatekeeper_status -> OK (legacy optional)")
    else:
        print(f"{_marker('✔', '[OK]')} eich_score_summary.gatekeeper_status -> present")

    for path in critical_fields:
        exists, value = _get_nested(report_json, path)
        if not exists or value in [None, "", [], {}, "N/A"]:
            print(f"{_marker('❌', '[ERROR]')} {path} -> missing or invalid")
            errors.append(path)
        else:
            print(f"{_marker('✔', '[OK]')} {path} -> OK")

    type_rules = [
        ("outcome_strength.placement_rate_percent", "number"),
        ("outcome_strength.median_salary_lpa", "number"),
        ("eich_score_summary.score_multipliers.accreditation_multiplier", "float"),
        ("eich_score_summary.score_multipliers.institution_vintage_multiplier", "float"),
        ("eich_score_summary.score_multipliers.city_tier_multiplier", "float"),
    ]

    for path, rule in type_rules:
        exists, value = _get_nested(report_json, path)
        if not exists:
            continue
        if rule == "number" and not _is_number(value):
            print(f"{_marker('❌', '[ERROR]')} {path} -> must be INT or FLOAT")
            errors.append(path)
        elif rule == "float" and not isinstance(value, (int, float)):
            print(f"{_marker('❌', '[ERROR]')} {path} -> must be FLOAT")
            errors.append(path)

    for path in warning_fields:
        exists, value = _get_nested(report_json, path)
        if not exists or value in [None, "", [], {}]:
            print(f"{_marker('⚠', '[WARN]')} {path} -> missing")
            warnings.append(path)
        else:
            print(f"{_marker('✔', '[OK]')} {path} -> OK")

    return errors, warnings
