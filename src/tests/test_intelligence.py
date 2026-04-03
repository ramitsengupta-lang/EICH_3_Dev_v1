from src.intelligence_engine.intelligence_engine import generate_intelligence

# -------------------------
# MOCK INPUT (CONTROLLED)
# -------------------------
parsed = {
    "institution_profile": {
        "naac_grade": "A++",
        "sanctioned_intake_total": 2000
    },
    "governing_body": {
        "name": "PSG Trust"
    },
    "associated_entities": [
        {"name": "PSG Arts"},
        {"name": "PSG Medical"}
    ],
    "outcome_strength": {
        "placement_rate_overall": 85,
        "median_salary_overall": 7
    }
}

score_data = {
    "final_score": 80
}

# -------------------------
# RUN TEST
# -------------------------
result = generate_intelligence(parsed, score_data, debug=True)

print("\nFINAL OUTPUT:\n", result)