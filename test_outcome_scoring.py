import json

# IMPORT YOUR MODULES
from src.ai_engine.ai_identifier import identify_institution
from src.ai_engine.ai_extractor import extract_institution_data
from src.ai_engine.json_repair import repair_and_parse
from src.scoring_engine.eich_scoring_engine import compute_final_score


def run_test(institution_name, city):

    print("\n==============================")
    print("TEST: OUTCOME + SCORE")
    print("==============================\n")

    # -----------------------------
    # STEP 1 — IDENTIFIER
    # -----------------------------
    identity = identify_institution(institution_name, city, debug=True)

    print("\n[IDENTIFIER OUTPUT]")
    print(identity)

    # -----------------------------
    # STEP 2 — EXTRACTOR
    # -----------------------------
    raw_output = extract_institution_data(identity, debug=True)

    print("\n[RAW EXTRACTOR OUTPUT]")
    print(raw_output)

    # -----------------------------
    # STEP 3 — JSON REPAIR
    # -----------------------------
    try:
        parsed = repair_and_parse(raw_output)
    except Exception as e:
        print("\n❌ JSON PARSE FAILED:", e)
        return

    print("\n[PARSED JSON OUTPUT]")
    print(json.dumps(parsed, indent=2))

    # -----------------------------
    # STEP 4 — OUTCOME EXTRACTION
    # -----------------------------
    outcome = parsed.get("outcome_strength", {})

    print("\n==============================")
    print("OUTCOME STRENGTH")
    print("==============================")
    print(json.dumps(outcome, indent=2))

    # -----------------------------
    # STEP 5 — SCORING
    # -----------------------------
    try:
        score = compute_final_score(parsed)
    except Exception as e:
        print("\n❌ SCORING FAILED:", e)
        return

    print("\n==============================")
    print("FINAL SCORE")
    print("==============================")
    print(score)

    print("\n==============================\n")


# -----------------------------
# RUN TEST
# -----------------------------
if __name__ == "__main__":
    run_test("Loyola College", "Chennai")