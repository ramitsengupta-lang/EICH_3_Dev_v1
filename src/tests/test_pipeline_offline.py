from src.scoring_engine.eich_scoring_engine import compute_final_score
from src.reporting_engine.report_builder import build_report
from src.reporting_engine.dashboard_renderer import render_dashboard
from src.intelligence_engine.intelligence_engine import generate_intelligence

import json
from pathlib import Path

if __name__ == "__main__":
    print("=== OFFLINE PIPELINE TEST ===")

    # STEP 2 — LOAD SAMPLE DATA
    data_path = Path("data/sample_psg.json")
    data = json.loads(data_path.read_text(encoding="utf-8"))

    # STEP 3 — RUN PIPELINE (MANUAL)
    validated_data = data
    score_data = compute_final_score(validated_data, debug=True)
    intelligence_data = generate_intelligence(validated_data, score_data, debug=True)
    report = build_report(
        validated_data,
        score_data,
        intelligence_data,
        debug=True
    )
    output_path = "output/report/test_offline.html"
    render_dashboard(report, output_path)

    # STEP 4 — PRINT OUTPUT
    print("\n=== FINAL OUTPUT ===")
    print("Opportunities:", intelligence_data.get("banking_opportunity_indicators"))
    print("Narrative:", intelligence_data.get("narrative"))
    print("Report:", output_path)
