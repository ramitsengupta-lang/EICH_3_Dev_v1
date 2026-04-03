from src.intelligence_engine.banking_opportunity import generate_banking_opportunities


data = {
    "outcome_strength": {
        "placement_rate_overall": 85,
        "median_salary_overall": 5.5
    },
    "institution_profile": {
        "sanctioned_intake": 2000
    },
    "institution_network": ["A", "B", "C", "D", "E", "F", "G", "H"]
}


print("\n==============================")
print("TEST: BANKING OPPORTUNITIES")
print("==============================\n")

result = generate_banking_opportunities(data)

for r in result:
    print(r)

print("\n==============================\n")