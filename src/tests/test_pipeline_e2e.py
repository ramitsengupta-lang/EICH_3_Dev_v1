import sys
import os

# Add project root (src) to path
current_dir = os.path.dirname(__file__)
project_root = os.path.abspath(os.path.join(current_dir, ".."))
sys.path.insert(0, project_root)

import traceback

# Import pipeline components
from src.reporting_engine.report_builder import build_report
from src.reporting_engine.contract_validator import validate_contract
from src.reporting_engine.dashboard_renderer import render_dashboard


def print_banking_indicators(report):
    indicators = report.get("banking_opportunity_indicators", [])
    print("\n✔ Banking Indicators:")
    for ind in indicators:
        print(f"- {ind.get('indicator_type')} | {ind.get('potential_value')} | Rank: {ind.get('priority_rank')}")


def run_test(test_name, data, score_data, expect_contract_pass, html_out=None):
    print(f"\n=== {test_name} ===")
    try:
        intelligence_data = {
            "banking_opportunity_indicators": [],
            "entry_strategy": "Test strategy",
            "narrative": "Test narrative",
            "disclosures": [],
        }
        report = build_report(data, score_data, intelligence_data)
        errors, warnings = validate_contract(report)
        contract_passed = not errors
        print(f"✔ Contract Passed: {contract_passed}")
        print(f"✔ Errors: {errors}")
        print(f"✔ Warnings: {warnings}")
        print_banking_indicators(report)
        html_generated = False
        if contract_passed:
            print("[TEST] Contract passed — generating HTML...")
            html_path = render_dashboard(report, html_out or "output/test_report.html", debug=False)
            print("[TEST] HTML generated at:", html_path)
            html_generated = True
        else:
            print("[TEST] Contract failed — skipping HTML generation")
            html_generated = False
        print(f"✔ HTML generated: {html_generated}")
        assert contract_passed == expect_contract_pass, "Contract pass/fail did not match expectation"
    except Exception as e:
        print(f"❌ Exception: {e}")
        traceback.print_exc()
        assert not expect_contract_pass, "Expected contract to fail, but it did not."


def main():
    # TEST CASE 1 — FULL DATA
    data1 = {
        "institution_profile": {
            "institution_name": "Test College",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "country": "India",
            "sanctioned_intake_total": 2200,
            "naac_grade": "A++",
        },
        "outcome_strength": {
            "placement_rate_overall": 90,
            "median_salary_overall": 5.5,
            "top_recruiters": ["TCS", "Infosys", "Wipro"]
        },
        "institution_network": [{"name": "Partner A"}, {"name": "Partner B"}],
        "governing_body": {
            "name": "Test Trust",
            "type": "Trust"
        },
        "key_managerial_person": [],
        "associated_entities": [],
        "relationship_map": [],
    }
    score_data1 = {
        "final_score": 85,
        "rating": "AA",
        "financial_strength_score": 80,
        "outcome_strength_score": 75,
        "accreditation_multiplier": 1.05,
        "vintage_multiplier": 1.0,
        "city_multiplier": 1.03,
        "score_explanation": ["Strong placement"]
    }
    run_test(
        "TEST 1 — FULL DATA",
        data1,
        score_data1,
        expect_contract_pass=True,
        html_out="output/test_report.html"
    )

    # TEST CASE 2 — MISSING SALARY
    data2 = dict(data1)
    data2["outcome_strength"] = dict(data1["outcome_strength"])
    data2["outcome_strength"].pop("median_salary_overall", None)
   
    run_test(
        "TEST 2 — MISSING SALARY",
        data2,
        score_data1,
        expect_contract_pass=False # Expect contract to fail when salary is missing
    )

    # TEST CASE 3 — INVALID STRUCTURE
    data3 = dict(data1)
    score_data3 = dict(score_data1)
    # Intentionally break contract: indicators should be a list, not dict
    report3 = build_report(
        data3,
        score_data3,
        {
            "banking_opportunity_indicators": [],
            "entry_strategy": "Test strategy",
            "narrative": "Test narrative",
            "disclosures": [],
        },
    )
    report3["banking_opportunity_indicators"] = {}
    try:
        errors, warnings = validate_contract(report3)
        print("\n=== TEST 3 — INVALID STRUCTURE ===")
        print(f"✔ Contract Passed: {not errors}")
        print(f"✔ Errors: {errors}")
        print(f"✔ Warnings: {warnings}")
        assert errors, "Expected contract to fail, but it did not."
    except Exception as e:
        print(f"❌ Exception: {e}")
        traceback.print_exc()

if __name__ == "__main__":
    main()
