def evaluate_test_case(result: dict) -> dict:
    # 1. Initialize
    identifier_status = "PASS"
    extraction_status = "PASS"
    integrity_status = "PASS"
    trustees_status = "ACCEPTABLE"
    score_status = "PASS"
    overall_status = "PASS"
    issues = []

    identity = result.get("identity", {})
    parsed = result.get("parsed", {})
    score = result.get("score", {})
    contract_passed = result.get("contract_passed", True)

    # 2. Identifier check
    website = identity.get("website")
    confidence = identity.get("confidence_score", 0)
    if not website or confidence < 0.5:
        identifier_status = "FAIL"
        issues.append("Identifier: Missing website or low confidence")

    # 3. Extraction check
    placement = None
    median_salary = None
    outcome = parsed.get("outcome_strength", {})
    if isinstance(outcome, dict):
        placement = outcome.get("placement_rate_percent")
        median_salary = outcome.get("median_salary_lpa")
    if placement is not None and not (0 <= placement <= 100):
        extraction_status = "FAIL"
        issues.append("Extraction: Invalid placement_rate_percent")
    if median_salary is not None and not (1 <= median_salary <= 20):
        extraction_status = "FAIL"
        issues.append("Extraction: Invalid median_salary_lpa")

    # 4. Integrity check
    if placement is not None and placement < 5:
        integrity_status = "FAIL"
        issues.append("Integrity: placement_rate_percent < 5 (unrealistic)")

    # 5. Trustee validation
    trustees_status = "ACCEPTABLE"
    trustees = []
    governing_body = parsed.get("governing_body", {})
    if isinstance(governing_body, dict):
        trustees = governing_body.get("key_trustees", [])
    if isinstance(trustees, list) and trustees:
        strong_found = False
        weak_only = True
        for trustee in trustees:
            name = trustee.get("name")
            confidence = trustee.get("confidence_score")
            if not name or confidence is None:
                trustees_status = "FAIL"
                issues.append("Trustees: Invalid trustee entry (missing name or confidence)")
                break
            if confidence < 0.3:
                trustees_status = "FAIL"
                issues.append("Trustees: Low confidence trustee (<0.3)")
                break
            if confidence > 0.6:
                strong_found = True
                weak_only = False
        if trustees_status != "FAIL":
            if strong_found:
                trustees_status = "PASS"
            else:
                trustees_status = "WEAK"
                issues.append("Trustees: Only medium-confidence trustees found")
    else:
        trustees_status = "ACCEPTABLE"

    # 6. Score check
    final_score = score.get("final_score")
    if final_score is None or not (40 <= final_score <= 95):
        score_status = "FAIL"
        issues.append("Score: final_score missing or out of range")

    # 7. Contract check
    if not contract_passed:
        overall_status = "FAIL"
        issues.append("Contract: contract_passed is False")

    # 8. Final overall logic
    for status in [identifier_status, extraction_status, integrity_status, trustees_status, score_status]:
        if status == "FAIL":
            overall_status = "FAIL"
            break

    return {
        "identifier": identifier_status,
        "extraction": extraction_status,
        "integrity": integrity_status,
        "trustees": trustees_status,
        "score": score_status,
        "overall": overall_status,
        "issues": issues
    }
