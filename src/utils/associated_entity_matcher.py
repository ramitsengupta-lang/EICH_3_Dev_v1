"""
Deterministic matching for associated entities.
"""

import re


ORG_SUFFIXES = {
    "ltd",
    "limited",
    "llp",
    "inc",
    "incorporated",
    "corp",
    "corporation",
    "co",
    "company",
    "society",
    "trust",
    "foundation",
    "ngo",
}

PERSON_TITLES = {
    "dr",
    "rev",
    "prof",
    "mr",
    "mrs",
    "ms",
    "miss",
    "fr",
    "sr",
    "sri",
}

GATEKEEPER_ENTITY_TYPES = {
    "regulator",
    "regulatory authority",
    "accreditation body",
    "accreditor",
    "university",
    "affiliating university",
}

ROLE_KEYWORDS = {
    "principal": "principal",
    "secretary": "secretary",
    "rector": "rector",
    "chairman": "chairman",
    "chairperson": "chairperson",
    "president": "president",
    "director": "director",
    "trustee": "trustee",
    "correspondent": "correspondent",
    "vice chancellor": "vice chancellor",
    "chancellor": "chancellor",
}

ORG_ALIAS_MAP = {
    "society of jesus": "jesuits",
    "society of jesus jesuits": "jesuits",
    "jesuits": "jesuits",
}

PERSON_ALIAS_MAP = {}

SOURCE_TYPE_HINTS = {
    "government": ("ugc", "naac", "nirf", "government", "ministry", "ugc filing", "gazette"),
    "website": ("official website", "official websites", "website", ".edu", ".ac.in", ".edu.in"),
    "official": ("official source", "official listing", "official record"),
    "ai": ("ai", "model", "assistant"),
}

STRONG_SOURCE_TYPES = {"government", "website", "official"}


def _collapse_spaces(value: str) -> str:
    return re.sub(r"\s+", " ", value).strip()


def _clamp_score(value, default=0.0) -> float:
    try:
        return max(0.0, min(1.0, float(value)))
    except (TypeError, ValueError):
        return default


def derive_confidence_tier(confidence) -> str:
    value = _clamp_score(confidence, default=0.5)

    if value >= 0.80:
        return "high"
    if value >= 0.60:
        return "medium"
    return "low"


def has_strong_source_type(source_type: str) -> bool:
    return str(source_type or "").strip().lower() in STRONG_SOURCE_TYPES


def normalize_org_name(name) -> str:
    if not isinstance(name, str):
        return ""

    value = name.casefold()
    value = re.sub(r"[^\w\s]", " ", value)
    tokens = [token for token in _collapse_spaces(value).split(" ") if token]

    while tokens and tokens[-1] in ORG_SUFFIXES:
        tokens.pop()

    normalized = _collapse_spaces(" ".join(tokens))
    return ORG_ALIAS_MAP.get(normalized, normalized)


def _org_tokens(value: str) -> list[str]:
    return [token for token in normalize_org_name(value).split(" ") if token]


def normalize_person_name(name) -> str:
    if not isinstance(name, str):
        return ""

    value = name.casefold()
    value = re.sub(r"[^\w\s]", " ", value)
    tokens = [token for token in _collapse_spaces(value).split(" ") if token]
    tokens = [token for token in tokens if token not in PERSON_TITLES]

    normalized = _collapse_spaces(" ".join(tokens))
    return PERSON_ALIAS_MAP.get(normalized, normalized)


def normalize_role(role) -> str:
    if not isinstance(role, str):
        return ""

    value = _collapse_spaces(re.sub(r"[^\w\s]", " ", role.casefold()))

    for keyword, canonical in ROLE_KEYWORDS.items():
        if keyword in value:
            return canonical

    return value


def _dedupe_strings(values: list[str]) -> list[str]:
    deduped = []
    seen = set()

    for value in values:
        if not isinstance(value, str):
            continue
        normalized = _collapse_spaces(value)
        key = normalized.casefold()
        if not normalized or key in seen:
            continue
        seen.add(key)
        deduped.append(normalized)

    return deduped


def _normalize_kmp_entries(kmp_list: list[dict]) -> list[dict]:
    normalized = []

    for person in kmp_list or []:
        if not isinstance(person, dict):
            continue

        normalized_name = normalize_person_name(person.get("name"))
        normalized_role = normalize_role(
            person.get("designation") or person.get("relationship_to_institution")
        )

        if normalized_name:
            normalized.append({
                "name": normalized_name,
                "role": normalized_role,
                "raw_name": person.get("name"),
            })

    return normalized


def _extract_candidate_governing_body(candidate: dict) -> str:
    evidence = candidate.get("evidence")
    if isinstance(evidence, dict):
        governing_body_match = evidence.get("governing_body_match")
        if isinstance(governing_body_match, str) and governing_body_match.strip():
            return governing_body_match

    for key in ["governing_body", "governing_body_name", "shared_governing_body"]:
        value = candidate.get(key)
        if isinstance(value, str) and value.strip():
            return value

    return ""


def _extract_candidate_kmp(candidate: dict) -> list[dict]:
    evidence = candidate.get("evidence")
    if isinstance(evidence, dict):
        kmp_matches = evidence.get("kmp_matches")
        if isinstance(kmp_matches, list):
            return kmp_matches

    for key in ["shared_kmp", "kmp_matches", "key_managerial_person"]:
        value = candidate.get(key)
        if isinstance(value, list):
            return value

    return []


def _extract_source(candidate: dict) -> str | None:
    evidence = candidate.get("evidence")
    if isinstance(evidence, dict):
        source = evidence.get("source")
        if isinstance(source, str) and source.strip():
            return source.strip()

    for key in ["source", "evidence_source"]:
        value = candidate.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()

    return None


def _normalize_candidate_kmp(candidate_kmp: list[dict | str]) -> list[dict]:
    normalized = []

    for item in candidate_kmp or []:
        if isinstance(item, dict):
            raw_name = item.get("name")
            raw_role = item.get("role") or item.get("designation") or item.get("title")
        elif isinstance(item, str):
            raw_name = item
            raw_role = ""
        else:
            continue

        normalized_name = normalize_person_name(raw_name)
        normalized_role = normalize_role(raw_role)

        if normalized_name:
            normalized.append({
                "name": normalized_name,
                "role": normalized_role,
                "raw_name": raw_name,
            })

    return normalized


def _match_kmp(target_kmp: list[dict], candidate_kmp: list[dict]) -> list[str]:
    matches = []

    for candidate_person in candidate_kmp:
        for target_person in target_kmp:
            if candidate_person["name"] != target_person["name"]:
                continue

            candidate_role = candidate_person.get("role", "")
            target_role = target_person.get("role", "")

            if candidate_role and target_role and candidate_role != target_role:
                continue

            if not candidate_role and not target_role:
                continue

            matches.append(candidate_person["raw_name"] or target_person["raw_name"])
            break

    deduped = []
    seen = set()
    for match in matches:
        key = normalize_person_name(match)
        if key and key not in seen:
            seen.add(key)
            deduped.append(match)

    return deduped


def _build_relationship(governing_body_match: bool, kmp_matches: list[str]) -> str:
    if governing_body_match and kmp_matches:
        return "Both Shared Governance and KMP"
    if governing_body_match:
        return "Shared Governing Body"
    return "Shared Key Managerial Person"


def _governing_body_matches(target_name: str, candidate_name: str) -> bool:
    if not target_name or not candidate_name:
        return False

    if target_name == candidate_name:
        return True

    if target_name in candidate_name or candidate_name in target_name:
        return True

    target_tokens = _org_tokens(target_name)
    candidate_tokens = _org_tokens(candidate_name)

    if not target_tokens or not candidate_tokens:
        return False

    common_tokens = set(target_tokens) & set(candidate_tokens)
    if len(common_tokens) >= min(2, len(set(target_tokens)), len(set(candidate_tokens))):
        return True

    return False


def _infer_source_type(candidate: dict, source_note: str | None) -> str:
    raw_source_type = candidate.get("source_type")
    if isinstance(raw_source_type, str) and raw_source_type.strip():
        normalized = raw_source_type.strip().lower().replace("-", "_").replace(" ", "_")
        if normalized in {"official_website", "website", "gov", "government", "official", "ai"}:
            return normalized.replace("official_website", "website")
        return normalized

    text = (source_note or "").casefold()
    for source_type, hints in SOURCE_TYPE_HINTS.items():
        if any(hint in text for hint in hints):
            return source_type

    return "unknown"


def _build_evidence_lines(
    governing_body_match_name,
    kmp_matches: list[str],
    source_note: str | None,
    source_type: str,
) -> list[str]:
    lines = []

    if governing_body_match_name:
        lines.append(f"Shared governing body verified: {governing_body_match_name}.")
    if kmp_matches:
        lines.append(f"Shared KMP matches: {', '.join(kmp_matches)}.")
    if source_note:
        lines.append(f"Evidence source: {source_note}.")
    elif source_type != "unknown":
        lines.append(f"Evidence source type: {source_type}.")

    return _dedupe_strings(lines)


def _score_source_confidence(source_type: str, evidence_lines: list[str], governing_body_match: bool) -> float:
    if source_type == "government":
        return 0.9
    if source_type == "website":
        return 0.85
    if source_type == "official":
        return 0.8
    if source_type == "ai":
        return 0.55
    if governing_body_match and evidence_lines:
        return 0.6
    if evidence_lines:
        return 0.45
    return 0.2


def _score_role_confidence(governing_body_match: bool, kmp_matches: list[str]) -> float:
    if governing_body_match and kmp_matches:
        return 0.95
    if kmp_matches:
        return 0.85
    if governing_body_match:
        return 0.75
    return 0.35


def _score_ai_confidence(candidate: dict, governing_body_match: bool, kmp_matches: list[str]) -> float:
    for key in ["confidence_score", "confidence"]:
        if key in candidate:
            return _clamp_score(candidate.get(key), default=0.5)

    if governing_body_match and kmp_matches:
        return 0.85
    if governing_body_match or kmp_matches:
        return 0.7
    return 0.4


def _score_confidence_breakdown(
    candidate: dict,
    governing_body_match: bool,
    kmp_matches: list[str],
    source_type: str,
    evidence_lines: list[str],
) -> dict:
    return {
        "source": round(_score_source_confidence(source_type, evidence_lines, governing_body_match), 3),
        "role": round(_score_role_confidence(governing_body_match, kmp_matches), 3),
        "ai": round(_score_ai_confidence(candidate, governing_body_match, kmp_matches), 3),
    }


def _compute_total_confidence(confidence_breakdown: dict) -> float:
    return round(
        (confidence_breakdown["source"] * 0.45)
        + (confidence_breakdown["role"] * 0.35)
        + (confidence_breakdown["ai"] * 0.20),
        3,
    )


def _build_entity_payload(
    candidate: dict,
    relationship: str,
    governing_body_match_name,
    kmp_matches: list[str],
    verification_needed: bool,
    source_type: str | None = None,
    confidence_breakdown: dict | None = None,
    evidence_lines: list[str] | None = None,
) -> dict:
    source_note = _extract_source(candidate)
    normalized_source_type = source_type or _infer_source_type(candidate, source_note)
    normalized_evidence = evidence_lines or _build_evidence_lines(
        governing_body_match_name,
        kmp_matches,
        source_note,
        normalized_source_type,
    )
    breakdown = confidence_breakdown or _score_confidence_breakdown(
        candidate,
        bool(governing_body_match_name),
        kmp_matches,
        normalized_source_type,
        normalized_evidence,
    )
    confidence_score = _compute_total_confidence(breakdown)

    return {
        "name": candidate.get("name", "").strip(),
        "type": candidate.get("type", "").strip(),
        "relationship": relationship,
        "confidence_score": confidence_score,
        "confidence": confidence_score,
        "confidence_tier": derive_confidence_tier(confidence_score),
        "confidence_breakdown": breakdown,
        "source_type": normalized_source_type,
        "evidence": normalized_evidence,
        "verification_needed": verification_needed,
        "inclusion_status": "fallback" if verification_needed else "validated",
    }


def _fallback_associated_entities(
    candidates: list[dict],
    target_name: str,
) -> list[dict]:
    exploratory = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        candidate_name = candidate.get("name")
        candidate_type = candidate.get("type")

        if not isinstance(candidate_name, str) or not candidate_name.strip():
            continue
        if not isinstance(candidate_type, str) or not candidate_type.strip():
            continue

        normalized_candidate_name = normalize_org_name(candidate_name)
        if not normalized_candidate_name or normalized_candidate_name == target_name:
            continue

        exploratory.append(
            _build_entity_payload(
                candidate=candidate,
                relationship="Exploratory Lead",
                governing_body_match_name=None,
                kmp_matches=[],
                verification_needed=True,
                source_type="unverified",
                confidence_breakdown={
                    "source": 0.2,
                    "role": 0.35,
                    "ai": 0.4,
                },
                evidence_lines=[
                    "Exploratory lead only; no shared governing body or shared KMP evidence was validated.",
                ],
            )
        )

    seen = set()
    deduped = []
    for entity in exploratory:
        key = normalize_org_name(entity["name"])
        if key in seen:
            continue
        seen.add(key)
        deduped.append(entity)

    return deduped[:5]


def filter_associated_entities(data: dict) -> list[dict]:
    profile = data.get("institution_profile", {})
    target_name = normalize_org_name(profile.get("institution_name"))
    target_gb = normalize_org_name(data.get("governing_body", {}).get("name"))
    target_kmp = _normalize_kmp_entries(data.get("key_managerial_person", []))

    candidates = data.get("associated_entities", []) or []
    filtered = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue

        candidate_name = candidate.get("name")
        candidate_type = candidate.get("type")

        if not isinstance(candidate_name, str) or not candidate_name.strip():
            continue
        if not isinstance(candidate_type, str) or not candidate_type.strip():
            continue

        normalized_candidate_name = normalize_org_name(candidate_name)
        if not normalized_candidate_name or normalized_candidate_name == target_name:
            continue

        raw_candidate_gb = _extract_candidate_governing_body(candidate)
        candidate_gb = normalize_org_name(raw_candidate_gb)
        governing_body_match = _governing_body_matches(target_gb, candidate_gb)

        candidate_kmp = _normalize_candidate_kmp(_extract_candidate_kmp(candidate))
        kmp_matches = _match_kmp(target_kmp, candidate_kmp)

        if not governing_body_match and not kmp_matches:
            continue

        normalized_type = candidate_type.strip().casefold()
        if normalized_type in GATEKEEPER_ENTITY_TYPES and not (governing_body_match or kmp_matches):
            continue

        relationship = _build_relationship(governing_body_match, kmp_matches)
        entity_payload = _build_entity_payload(
            candidate=candidate,
            relationship=relationship,
            governing_body_match_name=(
                raw_candidate_gb or data.get("governing_body", {}).get("name")
                if governing_body_match else None
            ),
            kmp_matches=kmp_matches,
            verification_needed=False,
        )
        entity_payload["verification_needed"] = (
            entity_payload["confidence_score"] < 0.7
            or not has_strong_source_type(entity_payload["source_type"])
        )
        entity_payload["inclusion_status"] = (
            "fallback" if entity_payload["verification_needed"] else "validated"
        )
        filtered.append(entity_payload)

    filtered.sort(
        key=lambda item: (-item.get("confidence_score", 0), item.get("name", ""))
    )
    filtered = filtered[:10]

    if filtered:
        return filtered

    return _fallback_associated_entities(candidates, target_name)
