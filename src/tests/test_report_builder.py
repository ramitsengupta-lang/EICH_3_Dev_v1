from src.reporting_engine.report_builder import build_report

# -------------------------
# MOCK INPUTS (IMPORTANT)
# -------------------------

validated_data = {
    "institution_profile": {
        "naac_grade": "A++",
        "sanctioned_intake_total": 2000
    },
    "governing_body": {
        "name": "PSG Trust"
    }
}

score_result = {
    "final_score": 85
}

intelligence_data = {
    "banking_opportunity_indicators": [
        {
            "type": "Education Loan Opportunity",
            "signal": "NAAC grade A++ indicates strong student quality",
            "priority": "HIGH"
        },
        {
            "type": "Centralized Collection, CASA & Budgetary Control (Group Level)",
            "signal": "5 institutions under same trust",
            "priority": "HIGH"
        }
    ],
    "entry_strategy": "Test strategy",
    "narrative": "Test narrative"
}

# -------------------------
# RUN
# -------------------------

report = build_report(
    validated_data,
    score_result,
    intelligence_data,
    debug=True
)

# -------------------------
# VERIFY OUTPUT
# -------------------------

print("\n=== REPORT OUTPUT ===\n")

print(report.get("banking_opportunity_indicators"))