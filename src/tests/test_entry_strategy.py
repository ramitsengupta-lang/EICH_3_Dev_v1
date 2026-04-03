from src.intelligence_engine.entry_strategy import generate_entry_strategy

# MOCK DATA (aligned with your previous outputs)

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
    },
    {
        "type": "Vendor Ecosystem",
        "potential": "High",
        "why": "Strong institutional network (8 connections) enables vendor banking relationships"
    }
]

kmp = [
    {"name": "Mr. B", "designation": "Managing Trustee", "rm_role": "Gatekeeper"},
    {"name": "Mr. D", "designation": "Chairman", "rm_role": "Gatekeeper"},
    {"name": "Mr. F", "designation": "Secretary", "rm_role": "Gatekeeper"},
    {"name": "Dr. C", "designation": "Principal", "rm_role": "Decision Maker"},
]

data = {
    "outcome_strength": {
        "placement_rate_overall": 85,
        "median_salary_overall": 5.5
    },
    "institution_profile": {
        "sanctioned_intake": 2000
    }
}

print("\n==============================")
print("TEST: ENTRY STRATEGY")
print("==============================\n")

result = generate_entry_strategy(data, opportunities, kmp)

for key, value in result.items():
    print(f"{key}: {value}")

print("\n==============================\n")