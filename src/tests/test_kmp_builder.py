import json

from src.reporting_engine.report_builder import build_report

# --------------------------------------------------
# MOCK INPUT DATA (MINIMAL BUT SAFE)
# --------------------------------------------------

def get_mock_data():

    return {
        "header": {
            "institution_name": "Test College",
            "city": "Chennai",
            "state": "Tamil Nadu",
            "country": "India"
        },

        "key_managerial_person": [
            {"name": "Dr. A", "designation": "Professor", "relationship_to_institution": "Faculty"},
            {"name": "Mr. B", "designation": "Managing Trustee", "relationship_to_institution": "Trust"},
            {"name": "Dr. C", "designation": "Principal", "relationship_to_institution": "Institution"},
            {"name": "Mr. D", "designation": "Chairman", "relationship_to_institution": "Trust"},
            {"name": "Dr. E", "designation": "Dean", "relationship_to_institution": "Institution"},
            {"name": "Mr. F", "designation": "Secretary", "relationship_to_institution": "Trust"},
            {"name": "Dr. G", "designation": "Assistant Professor", "relationship_to_institution": "Faculty"}
        ],

        # Minimal placeholders (to avoid builder crash)
        "eich_score_summary": {
            "eich_score": 75,
            "rating": "AA"
        },

        "outcome_strength": {
            "placement_rate_percent": 80,
            "median_salary_lpa": 5.5
        },

        "financial_profile": {},

        "governing_body": {
            "entity_name": "Test Trust"
        },

        "banking_opportunity_indicators": []
    }


# --------------------------------------------------
# TEST FUNCTION
# --------------------------------------------------

def test_kmp_builder():

    print("\n==============================")
    print("TEST: KMP FILTER (PHASE 2)")
    print("==============================\n")

    data = get_mock_data()

    try:
        report = build_report(data, {}, debug=True)
    except Exception as e:
        print("❌ Builder failed:", e)
        return

    kmp_output = report.get("key_managerial_persons", [])

    print("\n[FINAL KMP OUTPUT]")
    print(json.dumps(kmp_output, indent=2))

    print("\n==============================")
    print("VALIDATION CHECKS")
    print("==============================")

    # -----------------------------
    # CHECK 1 — LIMIT
    # -----------------------------
    if len(kmp_output) <= 5:
        print("✔ PASS: Max 5 people")
    else:
        print("❌ FAIL: More than 5 people")

    # -----------------------------
    # CHECK 2 — NO EMPTY NAMES
    # -----------------------------
    if all(p.get("name") for p in kmp_output):
        print("✔ PASS: All names present")
    else:
        print("❌ FAIL: Missing name")

    # -----------------------------
    # CHECK 3 — ROLE TAGGING
    # -----------------------------
    if all("rm_role" in p for p in kmp_output):
        print("✔ PASS: rm_role assigned")
    else:
        print("❌ FAIL: rm_role missing")

    # -----------------------------
    # CHECK 4 — PRIORITY ORDER
    # -----------------------------
    designations = [p.get("designation", "").lower() for p in kmp_output]

    if any("trustee" in d or "chairman" in d for d in designations[:2]):
        print("✔ PASS: High priority roles on top")
    else:
        print("⚠ WARNING: Priority ordering may be off")

    print("\n==============================\n")


# --------------------------------------------------
# RUN
# --------------------------------------------------

if __name__ == "__main__":
    test_kmp_builder()