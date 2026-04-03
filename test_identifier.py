from src.ai_engine.ai_identifier import identify_institution
from src.ai_engine.website_validator import validate_website

# ---------------------------
# INPUT
# ---------------------------
institution_name = "Loyola College"
city = "Chennai"

# ---------------------------
# STEP 1: IDENTIFIER
# ---------------------------
identifier_result = identify_institution(institution_name, city, debug=True)

print("\n[STEP 1 OUTPUT - IDENTIFIER]")
print(identifier_result)

# ---------------------------
# STEP 2: SIMULATE GEMINI OUTPUT
# ---------------------------
# Manually simulate what Gemini would return
gemini_website = "https://www.loyolacollege.edu"

print("\n[STEP 2 OUTPUT - GEMINI SIMULATION]")
print("Gemini Website:", gemini_website)

# ---------------------------
# STEP 3: VALIDATOR
# ---------------------------
validated_website, confidence = validate_website(
    gemini_website,
    institution_name,
    debug=True
)

print("\n[STEP 3 OUTPUT - VALIDATOR]")
print("Validated Website:", validated_website)
print("Confidence Score:", confidence)