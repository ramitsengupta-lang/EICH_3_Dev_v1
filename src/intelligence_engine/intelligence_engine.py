def convert_signals_to_opportunities(parsed_data):
    opportunities = []

    outcome = parsed_data.get("outcome_strength", {})
    placement = outcome.get("placement_rate_percent")
    salary = outcome.get("median_salary_lpa")

    intake = parsed_data.get("institution_profile", {}).get("sanctioned_intake_total")

    # fallback if intake missing
    if not intake:
        intake = 1000

    # -------------------------
    # 1. SALARY ACCOUNT OPPORTUNITY
    # -------------------------
    if placement and salary:
        placed_students = int(intake * (placement / 100))
        total_salary_flow = placed_students * salary
        opportunities.append({
            "type": "Campus Salary Account Mandate",
            "signal": f"{placed_students} students placed annually with avg salary ₹{salary} LPA",
            "estimated_value": f"₹{round(total_salary_flow, 1)} Cr annual salary flow",
            "priority": "HIGH",
            "banking_angle": "Salary account capture + CASA float + cross-sell (cards, loans)"
        })

    # -------------------------
    # 2. FEE COLLECTION OPPORTUNITY
    # -------------------------
    if intake:
        avg_fee = 1.5  # LPA assumption
        total_fee_flow = intake * avg_fee
        opportunities.append({
            "type": "Institution Fee Collection",
            "signal": f"{intake} students with avg annual fee ₹{avg_fee} LPA",
            "estimated_value": f"₹{round(total_fee_flow, 1)} Cr annual fee flow",
            "priority": "HIGH",
            "banking_angle": "Payment gateway + escrow + transaction banking"
        })

    # -------------------------
    # 3. CROSS-SELL OPPORTUNITY
    # -------------------------
    if placement and salary:
        opportunities.append({
            "type": "Retail Cross-Sell (Loans/Cards)",
            "signal": "Young salaried graduates entering workforce",
            "estimated_value": "High cross-sell potential (cards, personal loans, auto loans)",
            "priority": "MEDIUM",
            "banking_angle": "Retail lending pipeline from salary accounts"
        })

    return opportunities
from src.intelligence_engine.banking_opportunity import generate_banking_opportunities


def generate_intelligence(parsed, score_data, debug=False):
    print("\n[INTELLIGENCE ENGINE] FUNCTION CALLED")
    data = parsed

    # -----------------------------
    # DATA EXTRACTION
    # -----------------------------
    outcome = data.get("outcome_strength", {})
    profile = data.get("institution_profile", {})
    governance = data.get("governing_body", {})

    placement = outcome.get("placement_rate_percent") or outcome.get("placement_rate_overall")
    salary = outcome.get("median_salary_lpa") or outcome.get("median_salary_overall")
    intake = profile.get("sanctioned_intake_total")
    institutions = governance.get("institutions_operated", [])
    naac = profile.get("naac_grade", "N/A")
    intake_missing = intake in [None, "", "null"]
    placement_missing = placement in [None, "", "null"]
    salary_missing = salary in [None, "", "null"]

    # -----------------------------
    # OPPORTUNITY GENERATION (NEW ENGINE)
    # -----------------------------
    print("\n[DEBUG DATA PASSED TO OPPORTUNITY ENGINE]")
    print(data.keys())
    opportunities = generate_banking_opportunities(data, debug)
    if not opportunities:
        intake = data.get("institution_profile", {}).get("sanctioned_intake_total") or 1000
        placement = data.get("outcome_strength", {}).get("placement_rate_overall") or 70
        salary = data.get("outcome_strength", {}).get("median_salary_overall") or 5

        estimated_students = int(intake * (placement / 100))
        estimated_value = round(estimated_students * salary, 1)

        opportunities = [{
            "type": "Campus Salary Account Mandate",
            "signal": f"{estimated_students} students with avg salary Rs{salary} LPA",
            "estimated_value": f"Rs{estimated_value} Cr annual flow",
            "priority": "HIGH",
            "banking_angle": "Salary accounts + CASA + cross-sell"
        }]

    disclosures = []
    if intake_missing:
        disclosures.append("Institution scale assumptions are inferred because sanctioned intake is unavailable.")
    if placement_missing:
        disclosures.append("Placement-linked opportunity sizing uses fallback assumptions because reported placement data is unavailable.")
    if salary_missing:
        disclosures.append("Salary-linked opportunity sizing uses fallback assumptions because reported salary data is unavailable.")

    # -----------------------------
    # SORT OPPORTUNITIES
    # -----------------------------
    priority_order = {"HIGH": 1, "MEDIUM": 2, "LOW": 3}
    banking_opportunity_indicators = sorted(
        opportunities,
        key=lambda x: priority_order.get(x.get("priority"), 99)
    )

    # -----------------------------
    # ENTRY STRATEGY
    # -----------------------------
    entry_strategy = (
        "Engage at trust level first, anchor centralized collection and CASA, "
        "then expand to education loan tie-ups"
    )

    # -----------------------------
    # SCALE HANDLING
    # -----------------------------
    if isinstance(intake, (int, float)) and intake > 0:
        scale_text = f"scale (~{int(intake)})"
    else:
        scale_text = "institutional scale not confirmed from source data"

    # -----------------------------
    # NARRATIVE
    # -----------------------------
    narrative = (
        f"Institution with NAAC {naac} and {scale_text} presents opportunity "
        f"for education loan sourcing and institutional cash flow banking.\n\n"
        f"Presence of governing trust and multiple entities enables centralized banking engagement "
        f"including CASA consolidation and budgetary control solutions."
    )
    if disclosures:
        narrative += "\n\nAssumption disclosures: " + " ".join(disclosures)

    # -----------------------------
    # FINAL OUTPUT
    # -----------------------------
    result = dict(data)
    result["banking_opportunity_indicators"] = banking_opportunity_indicators
    result["entry_strategy"] = entry_strategy
    result["narrative"] = narrative
    result["disclosures"] = disclosures
    result["intelligence"] = {
        "opportunity_count": len(banking_opportunity_indicators),
        "generated": True,
    }

    print("\n[INTELLIGENCE ENGINE OUTPUT]")
    try:
           print(str(result).replace("₹", "Rs"))
    except UnicodeEncodeError:
           sys.stdout.write(str(result).replace("₹", "Rs") + "\n")
           sys.stdout.flush()

    if debug:
        print("\n[INTELLIGENCE OUTPUT]")
        try:
              print(str(result).replace("₹", "Rs"))
        except UnicodeEncodeError:
              sys.stdout.write(str(result).replace("₹", "Rs") + "\n")
              sys.stdout.flush()

    return result

