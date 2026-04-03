from src.ai_engine.ai_extractor import extract_institution_data

identity = {
    "official_name": "Loyola College",
    "website": "https://www.loyolacollege.edu",
    "city": "Chennai",
    "state": "Tamil Nadu",
    "country": "India"
}

result = extract_institution_data(identity, debug=True)

print("\n--- EXTRACTOR OUTPUT ---\n")
print(result)
import json

print("\n--- CLEANED BLOCKS ---\n")

try:
    performance = json.loads(result.get("performance", "{}"))

    outcome = performance.get("outcome_strength", {})
    financial = performance.get("financial_profile", {})

    print("OUTCOME STRENGTH:\n", outcome)
    print("\nFINANCIAL PROFILE:\n", financial)

except Exception as e:
    print("Parsing error:", e)