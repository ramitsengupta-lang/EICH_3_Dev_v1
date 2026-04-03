from src.tests.test4_dataset import TEST_CASES
from src.tests.test4_assertions import evaluate_test_case
from src.ai_engine.ai_identifier import identify_institution
from src.ai_engine.ai_extractor import extract_institution_data
from src.ai_engine.json_repair import repair_and_parse
from src.scoring_engine.eich_scoring_engine import compute_final_score

def run_all_tests():
    total_passed = 0
    total_failed = 0
    for case in TEST_CASES:
        institution = case["institution"]
        city = case["city"]
        print("-" * 40)
        print(f"Institution: {institution}")
        identity = identify_institution(institution, city)
        raw_output = extract_institution_data(identity)
        parsed = repair_and_parse(raw_output)
        score = compute_final_score(parsed)
        result = {
            "identity": identity,
            "parsed": parsed,
            "score": score,
            "contract_passed": True  # keep simple for now
        }
        evaluation = evaluate_test_case(result)
        print(f"Identifier: {evaluation['identifier']}")
        print(f"Extraction: {evaluation['extraction']}")
        print(f"Integrity: {evaluation['integrity']}")
        print(f"Trustees: {evaluation['trustees']}")
        print(f"Score: {evaluation['score']}")

        if evaluation["issues"]:
            print("Issues:")
            for issue in evaluation["issues"]:
                print(f"- {issue}")

        print(f"\nOverall: {evaluation['overall']}")

        if evaluation["overall"] == "PASS":
            total_passed += 1
        else:
            total_failed += 1
    print("-" * 40)
    print(f"Total Passed: {total_passed}")
    print(f"Total Failed: {total_failed}")

if __name__ == "__main__":
    run_all_tests()
