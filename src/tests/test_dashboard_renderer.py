from src.reporting_engine.dashboard_renderer import render_dashboard

# -------------------------
# MOCK REPORT JSON (FINAL STRUCTURE)
# -------------------------

report_json = {
    "header": {
        "institution_name": "Test College",
        "city": "Chennai",
        "state": "Tamil Nadu",
        "country": "India",
        "report_date": "2026-04-02",
    },
    "governing_body": {
        "entity_name": "Test Trust",
        "entity_type": "Trust",
        "year_established": "2000",
        "registered_address": "Chennai"
    },
    "key_managerial_persons": [],
    "associated_entities": [],
    "relationship_map": [],
    "institution_profile": {
        "naac_grade": "A++",
        "sanctioned_intake_total": 2000,
        "regulatory_body": "UGC",
        "main_programs": [],
        "year_of_establishment": 2000,
        "affiliating_university": "Test University",
        "website": "https://example.edu",
    },
    "outcome_strength": {
        "placement_rate_percent": 85,
        "median_salary_lpa": 7,
        "higher_studies_percent": 10,
        "top_recruiters": [],
    },
    "eich_score_summary": {
        "eich_score": 85,
        "financial_strength_score": 80,
        "outcome_strength_score": 75,
        "gatekeeper_status": None,
        "rating": "AA",
        "score_explanation": [],
        "score_multipliers": {
            "accreditation_multiplier": 1.05,
            "institution_vintage_multiplier": 1.0,
            "city_tier_multiplier": 1.0
        },
        "outcome_score_source": "reported",
    },
    "institution_network": [],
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
        },
        {
            "type": "Trust-Level Banking Relationship",
            "signal": "Presence of governing trust",
            "priority": "MEDIUM"
        }
    ],
    "entry_strategy": "Test strategy",
    "narrative": "Test narrative"
}

# -------------------------
# OUTPUT FILE
# -------------------------

output_path = "test_dashboard.html"

# -------------------------
# RUN RENDER
# -------------------------

render_dashboard(report_json, output_path)

print("\nHTML generated at:", output_path)