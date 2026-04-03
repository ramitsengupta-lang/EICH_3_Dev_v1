def generate_banking_opportunities(data: dict, debug=False) -> list:
    """
    Generate actionable banking opportunities from cleaned data.
    """
    opportunities = []
    outcome = data.get("outcome_strength", {})
    profile = data.get("institution_profile", {})

    raw_placement_rate = outcome.get("placement_rate_percent") or outcome.get("placement_rate_overall")
    raw_salary = outcome.get("median_salary_lpa") or outcome.get("median_salary_overall")
    raw_intake = profile.get("sanctioned_intake_total") or profile.get("sanctioned_intake")

    placement_rate_missing = raw_placement_rate in [None, "", "null"]
    salary_missing = raw_salary in [None, "", "null"]
    intake_missing = raw_intake in [None, "", "null"]

    placement_rate = raw_placement_rate if not placement_rate_missing else 70
    salary = raw_salary if not salary_missing else 5
    intake = raw_intake if not intake_missing else 2000

    placed_students = outcome.get("placed_students")
    placed_students_inferred = False
    if placed_students in [None, "", "null"]:
        placed_students = int(intake * placement_rate / 100)
        placed_students_inferred = True

    assumptions = []
    if intake_missing:
        assumptions.append("sanctioned intake defaulted to 2000 because source data is unavailable")
    if placement_rate_missing:
        assumptions.append("placement rate defaulted to 70 because source data is unavailable")
    if salary_missing:
        assumptions.append("median salary defaulted to 5 LPA because source data is unavailable")
    if placed_students_inferred:
        assumptions.append("placed students inferred from intake and placement rate")

    estimate_basis = "observed"
    if assumptions:
        estimate_basis = "default-based" if intake_missing else "mixed"

    print(f"[DEBUG] placement_rate={placement_rate}, intake={intake}, placed_students={placed_students}, estimate_basis={estimate_basis}")
    salary_priority = "HIGH" if placement_rate >= 70 and salary >= 4 else ("MEDIUM" if placement_rate >= 50 else "LOW")
    fee_priority = "HIGH" if intake >= 1500 else ("MEDIUM" if intake >= 800 else "LOW")

    def build_meta(extra_assumptions=None):
        combined = list(assumptions)
        if extra_assumptions:
            combined.extend(extra_assumptions)
        return {
            "estimate_basis": estimate_basis,
            "inferred": bool(combined),
            "assumptions": combined,
            "source_flags": {
                "intake_missing": intake_missing,
                "placement_rate_missing": placement_rate_missing,
                "salary_missing": salary_missing,
                "placed_students_inferred": placed_students_inferred,
            },
        }

    salary_flow_cr = (placed_students * salary) / 100
    opportunities.append({
        "type": "Salary Account Mandate",
        "signal": f"Estimated ~{placed_students} students placed annually based on {'inferred institutional scale' if intake_missing else 'institutional scale'} with median salary ~₹{salary} LPA",
        "estimated_value": f"Estimated ₹{round(salary_flow_cr,1)} Cr annual salary flow",
        "priority": salary_priority,
        "rank": 1,
        "banking_angle": "Salary account capture, CASA float creation, and graduate cross-sell pipeline.",
        "execution_step": "Engage the placement cell to secure a campus salary account mandate for graduating students.",
        **build_meta(),
    })

    avg_fee = 2.0  # lakh
    fee_flow = intake * avg_fee
    fee_flow_cr = fee_flow / 100
    opportunities.append({
        "type": "Fee Collection",
        "signal": f"Estimated annual fee throughput from {'default intake assumption' if intake_missing else f'intake ~{intake}'} and average fee ~₹{avg_fee} lakh per student.",
        "estimated_value": f"Estimated ₹{round(fee_flow_cr,1)} Cr annual fee collections",
        "priority": fee_priority,
        "rank": 2,
        "banking_angle": "Collection accounts, payment gateway flows, and recurring institutional float.",
        "execution_step": "Pitch an integrated fee collection stack with payment gateway and reconciliation controls.",
        **build_meta(),
    })

    salary_flow_cr = (placed_students * (salary or 0)) / 100
    salary_casa = salary_flow_cr * 0.15
    institutional_casa = 20  # base conservative
    total_casa = salary_casa + institutional_casa
    opportunities.append({
        "type": "CASA Consolidation",
        "signal": "Estimated CASA pool from salary account balances and institutional operating balances across the group.",
        "estimated_value": f"Estimated ₹{round(total_casa,1)}–{round(total_casa*1.5,1)} Cr CASA potential across group entities",
        "priority": "HIGH" if total_casa >= 30 else ("MEDIUM" if total_casa >= 15 else "LOW"),
        "rank": 3,
        "banking_angle": "Operating balance capture through salary CASA and institutional current account balances.",
        "execution_step": "Engage trust and finance leadership to centralize operating balances and salary-linked CASA flows.",
        **build_meta(["institutional CASA base uses conservative fixed operating balance assumption of 20 Cr"]),
    })

    avg_ticket = 6  # lakh
    conversion = 0.12
    loan_book = placed_students * avg_ticket * conversion
    loan_book_cr = loan_book / 100
    opportunities.append({
        "type": "Loan Pipeline",
        "signal": f"Estimated lending base from ~{placed_students} placed students, average ticket ~₹{avg_ticket} lakh, and conversion ~{int(conversion * 100)}%.",
        "estimated_value": f"Estimated ₹{round(loan_book_cr,1)}–{round(loan_book_cr * 1.5,1)} Cr annual retail loan potential",
        "priority": "HIGH" if placed_students >= 1000 else ("MEDIUM" if placed_students >= 500 else "LOW"),
        "rank": 4,
        "banking_angle": "Graduate lending pipeline for education refinance, personal loans, and card cross-sell.",
        "execution_step": "Build a pre-approved student lending program linked to final-year placement outcomes.",
        **build_meta(["retail loan estimate uses average ticket of 6 lakh and conversion of 12%"]),
    })

    opportunities.sort(key=lambda x: x["rank"])
    return opportunities[:4]
