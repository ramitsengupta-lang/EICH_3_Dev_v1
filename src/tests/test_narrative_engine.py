from src.intelligence_engine.narrative_engine import generate_narrative


print("\n==============================")
print("TEST: NARRATIVE ENGINE")
print("==============================\n")

# -----------------------------
# MOCK DATA (aligned with your pipeline)
# -----------------------------
data = {
    "outcome_strength": {
        "placement_rate_overall": 85,
        "median_salary_overall": 5.5
    },
    "institution_profile": {
        "sanctioned_intake": 2000
    }
}

opportunities = [
    {
        "type": "Salary Accounts",
        "potential": "High",
        "why": "Placement ~85% and median salary ~₹5.5 LPA indicate strong salary account opportunity"
    },
    {
        "type": "Fee Collection",
        "potential": "High",
        "why": "Large student intake (2000) ensures recurring fee inflows"
    }
]

strategy = {
    "primary_target": {
        "name": "Mr. B",
        "designation": "Managing Trustee"
    }
}

# -----------------------------
# RUN TEST
# -----------------------------
result = generate_narrative(data, opportunities, strategy)

print(result)

print("\n==============================\n")
