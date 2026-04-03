from src.data_engine.sanity_filter import sanitize_outcome
"""
EICH SYSTEM
STEP 9 — SCORING ENGINE (FINAL STABLE VERSION)

Formula:
S_final = [(0.60 × F) + (0.40 × O)] × Multipliers

Where:
F = Financial Strength Score
O = Outcome Strength Score
"""

from src.scoring_engine.scoring_feature_layer import (
    build_normalized_scoring_payload,
    persist_feature_snapshot,
)

# ----------------------------------------
# SAFE VALUE HANDLER
# ----------------------------------------

def clean(value, default=0):
    if value in [None, "", "null"]:
        return default
    return value


# ----------------------------------------
# DERIVED OUTCOME METRICS
# ----------------------------------------

def derive_placement_rate_overall(data: dict):

    outcome = data.setdefault("outcome_strength", {})
    placement_rate_overall = outcome.get("placement_rate_overall")

    ug = outcome.get("placement_rate_ug_3_year")
    pg = outcome.get("placement_rate_pg_2_year")
    ug_students = outcome.get("ug_students")
    pg_students = outcome.get("pg_students")

    ug = None if ug in [None, "", "null"] else ug
    pg = None if pg in [None, "", "null"] else pg
    ug_students = None if ug_students in [None, "", "null"] else ug_students
    pg_students = None if pg_students in [None, "", "null"] else pg_students

    if (
        ug is not None and
        pg is not None and
        ug_students is not None and
        pg_students is not None and
        (ug_students + pg_students) > 0
    ):
        placement_rate_overall = (
            (ug * ug_students) + (pg * pg_students)
        ) / (ug_students + pg_students)

    outcome["placement_rate_overall"] = placement_rate_overall

    return placement_rate_overall


# ----------------------------------------
# FINANCIAL SCORE (BASIC / PROXY)
# ----------------------------------------

def compute_financial_score(data: dict):

    financial = data.get("financial_profile", {})
    profile = data.get("institution_profile", {})

    feature_states = data.get("_normalized_features", {})
    revenue_state = feature_states.get("revenue", {}).get("state")

    revenue = clean(financial.get("revenue"))
    margins = clean(financial.get("margins"))

    # ----------------------------------------
    # PROXY MODE (if financials missing)
    # ----------------------------------------

    # Migration note: explicit unknown vs low-observed split.
    # Keep proxy path only for unknown revenue, not observed 0.
    if revenue_state == "unknown":
        intake = clean(profile.get("sanctioned_intake_total"), 0)
        naac = profile.get("naac_grade", "None")
        if isinstance(naac, str):
            naac = naac.strip().upper().split("(")[0].strip()

        # If both revenue and intake are missing, fall back to NAAC-only proxy
        if not intake:
            naac_fallback_map = {
                "A++": 85,
                "A+": 75,
                "A": 65,
                "B++": 55
            }
            proxy_score = naac_fallback_map.get(naac, 40)
            return round(proxy_score, 2), "proxy"

        # Demand proxy
        demand_score = min(intake / 50, 100)  # scaling

        # Accreditation efficiency
        naac_map = {
            "A++": 90,
            "A+": 80,
            "A": 70,
            "B++": 60,
            "None": 40
        }

        accreditation_score = naac_map.get(naac, 50)

        # Combined proxy score
        proxy_score = (0.6 * demand_score) + (0.4 * accreditation_score)

        return round(proxy_score, 2), "proxy"

    # ----------------------------------------
    # DIRECT MODE (if financials present)
    # ----------------------------------------

    revenue_score = min(revenue / 10, 100)   # scale normalization
    margin_score = min(margins * 2, 100)

    final_financial = (0.7 * revenue_score) + (0.3 * margin_score)

    return round(final_financial, 2), "direct"


# ----------------------------------------
# OUTCOME SCORE (UPDATED SCHEMA)
# ----------------------------------------

def compute_outcome_score(data: dict):

    outcome = data.get("outcome_strength", {})

    placement = derive_placement_rate_overall(data)
    salary = outcome.get("median_salary_overall")
    top_recruiters = outcome.get("top_recruiters", []) or []
    outcome_source = "reported"
    salary_estimated = None

    weighted_components = []

    if placement not in [None, "", "null"]:
        weighted_components.append((0.6, placement))

    if salary not in [None, "", "null"]:
        salary_score = min((salary / 10) * 100, 100)
        weighted_components.append((0.4, salary_score))
    elif placement not in [None, "", "null"]:
        salary_estimated = min(placement / 2, 80)
        weighted_components.append((0.4, salary_estimated))
        outcome_source = "inferred"

    # Fallback proxy when placement and salary are missing but recruiters exist
    if not weighted_components and top_recruiters:
        inferred_placement = 65.0
        inferred_salary_score = 45.0
        weighted_components.append((0.6, inferred_placement))
        weighted_components.append((0.4, inferred_salary_score))
        outcome_source = "inferred"
        salary_estimated = inferred_salary_score

    if not weighted_components:
        return 0, outcome_source, salary_estimated

    total_weight = sum(weight for weight, _ in weighted_components)
    weighted_score = sum(
        weight * value for weight, value in weighted_components
    ) / total_weight

    return round(weighted_score, 2), outcome_source, salary_estimated


# ----------------------------------------
# MULTIPLIERS
# ----------------------------------------

def compute_multipliers(data: dict):

    profile = data.get("institution_profile", {})

    naac = profile.get("naac_grade", "None")
    city = profile.get("city", "")

    # Accreditation multiplier
    acc_map = {
        "A++": 1.05,
        "A+": 1.03,
        "A": 1.02,
        "B++": 0.95,
        "None": 0.90
    }

    accreditation_multiplier = acc_map.get(naac, 1.0)

    # City multiplier (basic)
    metro_cities = ["Chennai", "Mumbai", "Delhi", "Bangalore", "Hyderabad"]

    city_multiplier = 1.03 if city in metro_cities else 1.0

    # Vintage multiplier (optional placeholder)
    vintage_multiplier = 1.0

    return {
        "accreditation_multiplier": accreditation_multiplier,
        "city_multiplier": city_multiplier,
        "vintage_multiplier": vintage_multiplier
    }


# ----------------------------------------
# FINAL SCORE
# ----------------------------------------

def compute_final_score(data: dict, debug=False):

    # Sanitize outcome data before scoring
    data["outcome_strength"] = sanitize_outcome(
        data.get("outcome_strength", {})
    )

    # ----------------------------------------
    # COMPONENT SCORES
    # ----------------------------------------

    normalized_bundle = build_normalized_scoring_payload(data)
    normalized_data = normalized_bundle["normalized_data"]
    snapshot = normalized_bundle["snapshot"]
    snapshot_path = persist_feature_snapshot(snapshot)

    derive_placement_rate_overall(normalized_data)

    F, financial_model = compute_financial_score(normalized_data)
    O, outcome_source, salary_estimated = compute_outcome_score(normalized_data)

    multipliers = compute_multipliers(normalized_data)

    # ----------------------------------------
    # BASE SCORE
    # ----------------------------------------

    base_score = (0.6 * F) + (0.4 * O)

    # ----------------------------------------
    # APPLY MULTIPLIERS
    # ----------------------------------------

    final_score = base_score * \
        multipliers["accreditation_multiplier"] * \
        multipliers["city_multiplier"] * \
        multipliers["vintage_multiplier"]

    final_score = round(min(final_score, 100), 2)

    # ----------------------------------------
    # RATING
    # ----------------------------------------

    rating = get_rating(final_score)

    # ----------------------------------------
    # BUILD EXPLANATION (FIXED POSITION)
    # ----------------------------------------

    score_explanation = build_score_explanation(normalized_data, F, O, financial_model)

    # ----------------------------------------
    # DEBUG TRACE
    # ----------------------------------------

    if debug:
        print("\nEICH SCORE TRACE")
        print("--------------------------------")
        print(f"Financial Model: {financial_model}")
        print(f"Financial Score (F): {F}")
        print(f"Outcome Score (O): {O}")
        print("\nMultipliers:")
        print(multipliers)
        print(f"\nBase Score: {base_score}")
        print(f"Final Score: {final_score}")
        print(f"Rating: {rating}")
        print(f"Explanation: {score_explanation}")
        print("--------------------------------\n")

    return {
        "final_score": final_score,
        "rating": rating,
        "financial_strength_score": F,
        "outcome_strength_score": O,
        "outcome_source": outcome_source,
        "salary_estimated": salary_estimated,
        "financial_model_used": financial_model,

        "score_explanation": score_explanation,

        "accreditation_multiplier": multipliers["accreditation_multiplier"],
        "city_multiplier": multipliers["city_multiplier"],
        "vintage_multiplier": multipliers["vintage_multiplier"],
        "feature_snapshot_id": snapshot.get("snapshot_id"),
        "feature_snapshot_path": snapshot_path,
    }


# ----------------------------------------
# RATING LOGIC
# ----------------------------------------

def get_rating(score):

    if score >= 90:
        return "AAA"
    elif score >= 80:
        return "AA"
    elif score >= 65:
        return "A"
    elif score >= 50:
        return "BBB"
    elif score >= 45:
        return "BB"
    elif score >= 35:
        return "B"
    else:
        return "C"
# ----------------------------------------
# SCORE EXPLANATION BUILDER
# ----------------------------------------

def build_score_explanation(data: dict, F: float, O: float, model: str):

    explanation = []

    profile = data.get("institution_profile", {})
    outcome = data.get("outcome_strength", {})

    naac = profile.get("naac_grade")
    intake = profile.get("sanctioned_intake_total")
    placement = outcome.get("placement_rate_overall")

    if naac == "A++":
        explanation.append("Top-tier NAAC accreditation (A++)")
    elif naac in ["A+", "A"]:
        explanation.append("Strong NAAC accreditation")

    if intake and intake > 2000:
        explanation.append("High student intake indicating strong demand")

    if placement and placement > 75:
        explanation.append("Strong placement performance")
    elif placement and placement > 60:
        explanation.append("Moderate placement performance")

    if model == "proxy":
        explanation.append("Financial strength estimated using proxy model")

    if F > 70:
        explanation.append("Strong financial strength indicators")

    if O > 70:
        explanation.append("Strong outcome performance indicators")

    return explanation
