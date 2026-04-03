def generate_entry_strategy(data: dict, opportunities: list, kmp: list) -> dict:
    """
    Generate actionable meeting strategy for banker.
    """
    # Step 1 — Identify primary target
    primary = None
    for person in kmp:
        if person.get("rm_role") == "Gatekeeper":
            primary = person
            break
    if not primary:
        for person in kmp:
            if person.get("rm_role") == "Decision Maker":
                primary = person
                break
    if not primary and kmp:
        primary = kmp[0]

    # Step 2 — Build strategy
    if primary:
        reason = "Controls financial decisions" if primary.get("rm_role") == "Gatekeeper" else "Influences operational and student services"
        primary_target = {
            "name": primary.get("name"),
            "designation": primary.get("designation"),
            "reason": reason
        }
    else:
        primary_target = None

    # Step 3 — Approach strategy
    if primary and primary.get("rm_role") == "Gatekeeper":
        approach_strategy = "Approach via institutional banking relationship pitch"
    else:
        approach_strategy = "Approach via operational efficiency and student services"

    # Step 4 — Pitch focus
    pitch_focus = [p["type"] for p in opportunities[:2]]

    # Step 5 — Meeting narrative (robust)
    outcome = data.get("outcome_strength", {})
    profile = data.get("institution_profile", {})
    placement = outcome.get("placement_rate_overall")
    salary = outcome.get("median_salary_overall")
    intake = profile.get("sanctioned_intake")
    print("DEBUG placement:", placement)
    print("DEBUG salary:", salary)
    print("DEBUG intake:", intake)
    narrative_parts = []
    if placement is not None and salary is not None:
        narrative_parts.append(
            f"With ~{placement}% placement and median salary ~₹{salary} LPA, the institution presents strong salary account potential"
        )
    if intake is not None:
        narrative_parts.append(
            f"supported by a large intake base (~{intake} students) enabling fee collection flows"
        )
    if not narrative_parts:
        narrative = "Institution shows potential for structured banking engagement based on operational scale and student base"
    else:
        narrative = ", ".join(narrative_parts)
    meeting_narrative = narrative

    return {
        "primary_target": primary_target,
        "approach_strategy": approach_strategy,
        "pitch_focus": pitch_focus,
        "meeting_narrative": meeting_narrative
    }
