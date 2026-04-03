import json

from src.intelligence_engine.intelligence_engine import generate_intelligence


def test_opportunities(json_path):

    print("\n==============================")
    print("LOCAL OPPORTUNITY TEST")
    print("==============================\n")

    # -----------------------------
    # LOAD JSON
    # -----------------------------
    with open(json_path, "r", encoding="utf-8") as f:
        parsed = json.load(f)

    # -----------------------------
    # DUMMY SCORE (if needed)
    # -----------------------------
    score_data = parsed.get("eich_score_summary", {})

    # -----------------------------
    # RUN ONLY INTELLIGENCE
    # -----------------------------
    result = generate_intelligence(parsed, score_data, debug=True)

    # -----------------------------
    # PRINT OUTPUT
    # -----------------------------
    print("\nOPPORTUNITIES:\n")
    for opp in result.get("banking_opportunity_indicators", []):
        print(opp)

    print("\nENTRY STRATEGY:\n")
    print(result.get("entry_strategy"))

    print("\nNARRATIVE:\n")
    print(result.get("narrative"))

    print("\n==============================\n")


if __name__ == "__main__":
    test_opportunities(
    r"D:\Market Scopping and Research\EICH 3 Development\EICH_3_Development\EICH3\output\EICH_DEBUG_PSG_College_of_Technology_20260331_201527.json"
)