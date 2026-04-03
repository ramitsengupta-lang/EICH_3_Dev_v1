import json
import os
from datetime import datetime

from src.ai_engine.ai_identifier import identify_institution
from src.ai_engine.ai_extractor import extract_institution_data
from src.ai_engine.json_repair import repair_and_parse
from src.intelligence_engine.intelligence_engine import generate_intelligence
from src.validation.validator import validate_data
from src.scoring_engine.eich_scoring_engine import compute_final_score
from src.reporting_engine.report_builder import build_report


# ----------------------------------------
# CONFIG
# ----------------------------------------

TEST_CASES = [
    ("Loyola College", "Chennai"),
    ("PSG College of Technology", "Coimbatore"),
    ("SRM Institute of Science and Technology", "Chennai")
]

BASE_OUTPUT_DIR = "output/phase6b_tests"


# ----------------------------------------
# HELPERS
# ----------------------------------------

def safe_folder_name(name):
    return name.lower().replace(" ", "_").replace(",", "")


def save_json(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


def log(stage, message):
    print(f"[{stage}] {message}")


# ----------------------------------------
# MAIN RUNNER
# ----------------------------------------

def run_test_case(institution_name, city):

    print("\n====================================")
    print(f"RUNNING: {institution_name} ({city})")
    print("====================================")

    # Create output folder
    folder_name = f"{safe_folder_name(institution_name)}_{safe_folder_name(city)}"
    output_dir = os.path.join(BASE_OUTPUT_DIR, folder_name)
    os.makedirs(output_dir, exist_ok=True)

    # -----------------------------
    # STEP 1 — IDENTIFIER
    # -----------------------------
    try:
        identity = identify_institution(institution_name, city, debug=True)
        save_json(identity, os.path.join(output_dir, "01_identifier.json"))
        log("IDENTIFIER", "Success")
    except Exception as e:
        log("IDENTIFIER ERROR", str(e))
        return

    # -----------------------------
    # STEP 2 — EXTRACTOR
    # -----------------------------
    try:
        raw_output = extract_institution_data(identity, debug=True)

        with open(os.path.join(output_dir, "02_raw_extractor.txt"), "w", encoding="utf-8") as f:
            f.write(str(raw_output))

        log("EXTRACTOR", "Success")

    except Exception as e:
        log("EXTRACTOR ERROR", f"{institution_name}: {e}")
        return

    # -----------------------------
    # STEP 3 — JSON REPAIR
    # -----------------------------
    try:
        parsed = repair_and_parse(raw_output)
        save_json(parsed, os.path.join(output_dir, "03_parsed.json"))
        log("JSON REPAIR", "Success")
    except Exception as e:
        log("JSON REPAIR ERROR", str(e))
        return

    # -----------------------------
    # STEP 4 — VALIDATION
    # -----------------------------
    try:
        validated = validate_data(parsed, debug=True)
        save_json(validated, os.path.join(output_dir, "04_validated.json"))
        log("VALIDATION", "Success")
    except Exception as e:
        log("VALIDATION ERROR", str(e))
        return

    # -----------------------------
    # STEP 5 — SCORING
    # -----------------------------
    try:
        score = compute_final_score(validated, debug=True)
        save_json(score, os.path.join(output_dir, "05_score.json"))
        log("SCORING", "Success")
    except Exception as e:
        log("SCORING ERROR", str(e))
        return

    # -----------------------------
    # STEP 5.5 — INTELLIGENCE
    # -----------------------------
    try:
        intelligence = generate_intelligence(validated, score, debug=True)
        validated["intelligence"] = intelligence
        log("INTELLIGENCE", "Success")
    except Exception as e:
        log("INTELLIGENCE ERROR", str(e))
        return

    # -----------------------------
    # STEP 6 — REPORT BUILD
    # -----------------------------
    try:
        intelligence_data = validated.get("intelligence", {})

        if not intelligence_data:
            log("WARNING", "No intelligence data found")

        report = build_report(validated, score, intelligence_data, debug=True)
        save_json(report, os.path.join(output_dir, "06_final_report.json"))

        # -----------------------------
        # FINAL TEST CHECK
        # -----------------------------
        if not report.get("banking_opportunity_indicators"):
            print("\n❌ TEST FAILED: No banking opportunities generated")
        else:
            print("\n✅ TEST PASSED: Intelligence generated successfully")

        log("REPORT", "Success")

    except Exception as e:
        log("REPORT ERROR", str(e))
        return

    print(f"\n✅ COMPLETED: {institution_name}")
    print(f"📁 Output folder: {output_dir}")


# ----------------------------------------
# RUN ALL TEST CASES
# ----------------------------------------

if __name__ == "__main__":

    print("\n🚀 PHASE 6B — BATCH CALIBRATION RUN\n")

    success_count = 0

    for name, city in TEST_CASES:
        try:
            run_test_case(name, city)
            success_count += 1
        except Exception as e:
            print(f"\n❌ UNEXPECTED FAILURE: {name} → {e}")

    print("\n====================================")
    print(f"✅ COMPLETED: {success_count}/{len(TEST_CASES)} institutions")
    print("====================================\n")