def sanitize_outcome(outcome: dict) -> dict:
    """
    Clean and standardize outcome data for scoring.
    - placement_rate_overall: float in [5, 100] or None
    - median_salary_overall: float in [1, 20] (LPA) or None
    - top_recruiters: passthrough
    """
    def clean_placement(val):
        if val is None:
            return None
        try:
            if isinstance(val, str):
                v = val.lower().replace('%', '').replace('percent', '').strip()
                v = float(v)
            else:
                v = float(val)
            if v < 5 or v > 100:
                return None
            return v
        except Exception:
            return None

    def clean_salary(val):
        if val is None:
            return None
        try:
            v = float(val)
            if v > 1000:
                v = v / 100000  # Convert rupees to LPA
            if v < 1 or v > 20:
                return None
            return v
        except Exception:
            return None

    cleaned_placement = clean_placement(outcome.get("placement_rate_overall"))
    cleaned_salary = clean_salary(outcome.get("median_salary_overall"))
    top_recruiters = outcome.get("top_recruiters")
    if not isinstance(top_recruiters, list):
        top_recruiters = []

    return {
        "placement_rate_overall": cleaned_placement,
        "median_salary_overall": cleaned_salary,
        "top_recruiters": top_recruiters
    }
