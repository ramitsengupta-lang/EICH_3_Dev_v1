def generate_narrative(data: dict, opportunities: list, strategy: dict) -> str:
    """
    Generate concise banker-ready summary narrative.
    """
    placement = data.get("outcome_strength", {}).get("placement_rate_overall")
    salary = data.get("outcome_strength", {}).get("median_salary_overall")
    intake = data.get("institution_profile", {}).get("sanctioned_intake")
    top_opportunity = opportunities[0]["type"] if opportunities else "banking"

    narrative = (
        f"Institution demonstrates strong outcome performance with ~{placement}% placement and median salary ~₹{salary} LPA. "
        f"Combined with a student base of ~{intake}, it presents a high-potential opportunity for {top_opportunity.lower()} and related banking solutions. "
        f"Engagement should be initiated at the governing body level to unlock full relationship value."
    )
    return narrative
