"""
STRICT RULE — PHASE MANAGEMENT

On completion of EVERY phase:

1. PHASE_STATE.json MUST be updated
2. last_completed_phase MUST be set
3. next_phase MUST be defined
4. display_phase_completion() MUST reflect updated state

DO NOT proceed to next phase without updating this file.
"""

# -------------------------------------------------
# PHASE COMPLETION DISPLAY
# -------------------------------------------------
import json
from pathlib import Path

def display_phase_completion():
    phase_file = Path("PHASE_STATE.json")
    if not phase_file.exists():
        print("\n[PHASE] No phase file found.")
        return
    try:
        with open(phase_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        last_phase = data.get("last_completed_phase_name")
        next_phase = data.get("next_phase", {}).get("name")
        print("\n====================================")
        print(" PHASE COMPLETED")
        print("====================================")
        print(f"Completed: {last_phase}")
        print(f"➡ Next Phase: {next_phase}")
        print("====================================\n")
    except Exception as e:
        print(f"[PHASE] Error reading phase file: {e}")
"""
EICH MAIN ORCHESTRATOR (FINAL STABLE VERSION)

Pipeline:
Identify → Disambiguate → Normalize → Cache → Extract → Repair
→ Validate → Score → Report → Dashboard
"""

import argparse
import json
import sys
import os
from pathlib import Path
from datetime import datetime


# -------------------------------------------------
# IMPORTS
# -------------------------------------------------

from src.ai_engine.ai_identifier import identify_institution
from src.ai_engine.entity_disambiguator import disambiguate_entity

from src.utils.institution_normalizer import generate_institution_key

from src.ai_engine.cache_manager import (
    check_cache,
    load_cache,
    save_cache,
    is_cache_valid,
)

from src.ai_engine.ai_extractor import extract_institution_data
from src.ai_engine.json_repair import repair_and_parse

#  FIXED IMPORT
from src.validation.validator import validate_data

from src.scoring_engine.eich_scoring_engine import compute_final_score

from src.reporting_engine.report_builder import build_report
from src.reporting_engine.contract_validator import validate_contract
from src.reporting_engine.dashboard_renderer import render_dashboard



# -------------------------------------------------
# OUTPUT DIR SETUP (EICH3 ISOLATION)
# -------------------------------------------------
import os
from pathlib import Path
EICH_ENV = os.environ.get("EICH_ENV", "EICH3")
BASE_DIR = Path(__file__).resolve().parent.parent.parent / EICH_ENV

output_dir = BASE_DIR / "output"
output_dir.mkdir(parents=True, exist_ok=True)
history_file = output_dir / "run_history.json"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
PHASE7_REPORT_DIR = PROJECT_ROOT / "output" / "report" / "Phase 7 Testing"

DEBUG_DIR = Path("data/debug")
DEBUG_DIR.mkdir(parents=True, exist_ok=True)


def save_debug(stage, data):
    """Save intermediate data"""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    path = DEBUG_DIR / f"{stage}_{timestamp}.json"

    try:
        with open(path, "w", encoding="utf-8") as f:
            if isinstance(data, str):
                f.write(data)
            else:
                json.dump(data, f, indent=2, ensure_ascii=False, default=str)
    except Exception:
        pass


def save_json_file(data, path):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False, default=str)


def safe_name(value):
    import re

    return re.sub(r"[^A-Za-z0-9]+", "_", value).strip("_")


# -------------------------------------------------
# STAGE WRAPPER
# -------------------------------------------------

def run_stage(stage_name, func, *args, debug=False, **kwargs):

    print(f"\n[PIPELINE] Running: {stage_name}")

    try:
        result = func(*args, debug=debug, **kwargs)

        if debug:
            save_debug(stage_name.replace(" ", "_").lower(), result)

        print(f"[PIPELINE] OK {stage_name} completed")

        return result

    except Exception as e:
        import traceback

        print(f"[PIPELINE] FAILED {stage_name}")
        print("Error:", str(e))
        print("\nFULL TRACEBACK:\n")
        traceback.print_exc()

        sys.exit(1)


# -------------------------------------------------
# MAIN PIPELINE
# -------------------------------------------------

def run_pipeline(institution_name, city, debug=False):

    start_time = datetime.now()
    timestamp = start_time.strftime("%Y%m%d_%H%M%S")
    run_dir = PHASE7_REPORT_DIR / f"{safe_name(institution_name)}_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=True)

    debug_log = []
    print("\n====================================")
    print("EICH PIPELINE STARTED")
    print("Institution:", institution_name)
    print("City:", city)
    print("====================================")

    # STEP 1 — Identify
    institution = run_stage(
        "Institution Identification",
        identify_institution,
        institution_name,
        city,
        debug=debug,
    )
    save_json_file(institution, run_dir / "01_identifier.json")

    # STEP 2 — Disambiguate
    institution = run_stage(
        "Entity Disambiguation",
        disambiguate_entity,
        institution,
        city,
        debug=debug,
    )

    # STEP 3 — Normalize
    institution_key = run_stage(
        "Institution Normalization",
        generate_institution_key,
        institution,
        debug=debug,
    )

    # STEP 4 — Cache (disabled)
    if False:
        payload = load_cache(institution_key)
        extracted_data = payload["data"]

    else:
        # STEP 5 — AI Extraction
        ai_response = run_stage(
            "AI Extraction",
            extract_institution_data,
            institution,
            debug=debug,
        )
        with open(run_dir / "02_raw_extractor.txt", "w", encoding="utf-8") as f:
            f.write(str(ai_response))

        # STEP 6 — JSON Repair
        extracted_data = run_stage(
            "JSON Repair",
            repair_and_parse,
            ai_response,
            debug=debug,
        )
        save_json_file(extracted_data, run_dir / "03_parsed.json")

        save_cache(institution_key, extracted_data)

    # STEP 7 — Validation
    validated_data = run_stage(
        "Schema Validation",
        validate_data,
        extracted_data,
        debug=debug,
    )
    save_json_file(validated_data, run_dir / "04_validated.json")

    # STEP 8 — Scoring
    score_result = run_stage(
        "EICH Scoring",
        compute_final_score,
        validated_data,
        debug=debug,
    )
    save_json_file(score_result, run_dir / "05_score.json")

    # STEP 8.5 — Intelligence
    from src.intelligence_engine.intelligence_engine import generate_intelligence
    intelligence_data = generate_intelligence(
        validated_data,
        score_result,
        debug=debug
    )

    # STEP 9 — Report JSON
    report_json = run_stage(
        "Report Builder",
        build_report,
        validated_data,
        score_result,
        intelligence_data,
        debug=debug,
    )
    save_json_file(report_json, run_dir / "06_final_report.json")

    # STEP 10 — Contract Validation
    errors, warnings = validate_contract(report_json)

    if errors:
        print("\n[CONTRACT ERROR]")
        for field in errors:
            print(f"- {field}")
        print("[PIPELINE] Contract failed — skipping report generation")
        return

    if warnings:
        print("\n[CONTRACT WARNING]")
        for field in warnings:
            print(f"- {field}")

    # STEP 11 — Render HTML
    safe_inst = safe_name(institution_name)
    report_file = run_dir / f"EICH_{safe_inst}_{timestamp}.html"

    print("[PIPELINE] Contract passed — generating HTML report...")

    html_path = run_stage(
        "Dashboard Renderer",
        render_dashboard,
        report_json,
        str(report_file),
        
    )

    print("\n-------------------------------------")
    print("EICH REPORT GENERATED SUCCESSFULLY")
    print("-------------------------------------")
    print("Report location:")
    print(html_path)

    # -----------------------------
    #  FIXED: RUN HISTORY (CORRECT POSITION)
    # -----------------------------
    entry = {
        "institution": institution_name,
        "city": city,
        "report_path": str(html_path),
        "timestamp": timestamp
    }

    if history_file.exists():
        try:
            history = json.loads(history_file.read_text(encoding="utf-8"))
        except:
            history = []
    else:
        history = []

    history.insert(0, entry)
    history = history[:20]

    history_file.write_text(
        json.dumps(history, indent=2, ensure_ascii=False),
        encoding="utf-8"
    )

    # -----------------------------
    # END
    # -----------------------------
    end_time = datetime.now()
    print("\nPipeline runtime:", end_time - start_time)


# -------------------------------------------------
# CLI
# -------------------------------------------------

def main():

    parser = argparse.ArgumentParser(description="Run EICH Pipeline")

    parser.add_argument("--institution", required=True)
    parser.add_argument("--city", required=True)
    parser.add_argument("--debug", action="store_true")

    args = parser.parse_args()

    run_pipeline(
        institution_name=args.institution,
        city=args.city,
        debug=args.debug,
    )


if __name__ == "__main__":
    main()
    display_phase_completion()
