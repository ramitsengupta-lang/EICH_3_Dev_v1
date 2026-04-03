import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from src.intelligence_engine.intelligence_engine import generate_intelligence
from src.reporting_engine.dashboard_renderer import render_dashboard
from src.reporting_engine.report_builder import build_report
from src.scoring_engine.eich_scoring_engine import compute_final_score
from src.utils.associated_entity_matcher import normalize_org_name
from src.validation.validator import validate_data


DEFAULT_OUTPUT_DIR = Path("output") / "report" / "Phase 7 Testing" / "Test Run Reports"
ALLOWED_MODES = {"rebuild-report", "render-only", "revalidate"}
RATING_VALUES = {"AAA", "AA", "A", "BBB", "BB", "B", "C"}
STRONG_ASSOCIATED_ENTITY_SOURCES = {"government", "website", "official"}
RECOMMENDED_FIX_BUCKETS = [
    "report_builder.py",
    "EICH_template.html",
    "intelligence fallback / disclosure logic",
    "validator / associated entity propagation",
    "contract validator tightening",
]


def parse_args():
    parser = argparse.ArgumentParser(description="Phase 7 Scan & Meet offline audit harness")
    parser.add_argument("--run-dir", required=True, help="Saved run directory to replay")
    parser.add_argument("--mode", default="rebuild-report", choices=sorted(ALLOWED_MODES))
    parser.add_argument("--output-dir", default=str(DEFAULT_OUTPUT_DIR))
    return parser.parse_args()


def load_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False, default=str)


def save_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        handle.write(text)


def safe_name(value):
    cleaned = []
    previous_was_sep = False
    for char in str(value or "institution"):
        if char.isalnum():
            cleaned.append(char)
            previous_was_sep = False
        elif not previous_was_sep:
            cleaned.append("_")
            previous_was_sep = True
    return "".join(cleaned).strip("_") or "institution"


def read_required_json(run_dir, file_name):
    path = run_dir / file_name
    if not path.exists():
        raise FileNotFoundError(f"Required file not found: {path}")
    return path, load_json(path)


def build_output_paths(institution_name, timestamp, output_dir, mode):
    prefix = f"{safe_name(institution_name)}_{timestamp}_test"
    paths = {
        "html": output_dir / f"{prefix}.html",
        "report_json": output_dir / f"{prefix}_report.json",
        "intelligence_json": output_dir / f"{prefix}_intelligence.json",
        "manifest_json": output_dir / f"{prefix}_manifest.json",
        "audit_json": output_dir / f"{prefix}_audit.json",
        "audit_md": output_dir / f"{prefix}_audit.md",
    }
    if mode == "revalidate":
        paths["validated_json"] = output_dir / f"{prefix}_validated.json"
        paths["score_json"] = output_dir / f"{prefix}_score.json"
    return paths


def flatten_data(value, prefix=""):
    flattened = {}
    if isinstance(value, dict):
        for key, item in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            flattened.update(flatten_data(item, next_prefix))
        if prefix and not value:
            flattened[prefix] = {}
        return flattened
    if isinstance(value, list):
        if prefix:
            flattened[prefix] = value
        else:
            flattened["root"] = value
        return flattened
    flattened[prefix or "root"] = value
    return flattened


def compare_dicts(baseline, regenerated):
    baseline_map = flatten_data(baseline)
    regenerated_map = flatten_data(regenerated)

    missing_fields = sorted(path for path in baseline_map if path not in regenerated_map)
    new_fields = sorted(path for path in regenerated_map if path not in baseline_map)
    changed_values = []

    for path in sorted(set(baseline_map) & set(regenerated_map)):
        if baseline_map[path] != regenerated_map[path]:
            changed_values.append(
                {
                    "path": path,
                    "baseline": baseline_map[path],
                    "regenerated": regenerated_map[path],
                }
            )

    return {
        "missing_fields": missing_fields,
        "changed_values": changed_values,
        "new_fields": new_fields,
    }


def add_check(checks, severity, category, code, message, path=None, cause_hint=None):
    checks.append(
        {
            "severity": severity,
            "category": category,
            "code": code,
            "message": message,
            "path": path,
            "cause_hint": cause_hint,
        }
    )


def run_audit_checks(report_json, intelligence_json=None, validated_json=None, score_json=None, baseline_report_json=None, baseline_intelligence_present=False):
    checks = []
    header = report_json.get("header", {})
    score_summary = report_json.get("eich_score_summary", {})
    governing_body = report_json.get("governing_body", {})
    governing_name = normalize_org_name(governing_body.get("entity_name") or governing_body.get("name"))
    kmp = report_json.get("key_managerial_persons", [])
    outcome = report_json.get("outcome_strength", {})
    profile = report_json.get("institution_profile", {})

    if not header.get("country"):
        add_check(checks, "warning", "data_completeness", "missing_header_country", "header.country is missing", "header.country", "report_builder omission")
    if not header.get("report_date"):
        add_check(checks, "warning", "data_completeness", "missing_header_report_date", "header.report_date is missing", "header.report_date", "report_builder omission")

    gatekeeper_status = score_summary.get("gatekeeper_status")
    if gatekeeper_status in RATING_VALUES and not score_summary.get("rating"):
        add_check(checks, "warning", "rendering_correctness", "gatekeeper_label_uses_rating", "eich_score_summary.gatekeeper_status contains a rating-style value", "eich_score_summary.gatekeeper_status", "report_builder or template labeling mismatch")

    key_trustees = governing_body.get("key_trustees", [])
    if any(isinstance(trustee, dict) and trustee.get("designation") and not trustee.get("role") for trustee in key_trustees):
        add_check(checks, "warning", "rendering_correctness", "trustee_role_display_mismatch", "Trustee entries contain designation but no role field for template display", "governing_body.key_trustees", "template expects trustee.role while builder provides designation")

    if kmp and any("experience" not in person or "email" not in person for person in kmp if isinstance(person, dict)):
        add_check(checks, "warning", "rendering_correctness", "kmp_template_fields_missing", "KMP entries are missing fields the template attempts to render", "key_managerial_persons", "filter_kmp_for_rm drops experience/email fields")

    if "associated_entities" not in report_json:
        add_check(checks, "warning", "structural_presence", "missing_associated_entities", "associated_entities is missing from report JSON", "associated_entities", "report_builder omission")
    else:
        for entity in report_json.get("associated_entities", []):
            if not isinstance(entity, dict):
                add_check(checks, "warning", "associated_entity_quality", "associated_entity_not_dict", "Associated entity payload must be a dict", "associated_entities", "validator normalization gap")
                continue

            required_fields = [
                "confidence_score",
                "confidence_breakdown",
                "source_type",
                "evidence",
            ]
            missing_fields = [field for field in required_fields if field not in entity or entity.get(field) in [None, "", [], {}]]
            if missing_fields:
                add_check(checks, "warning", "associated_entity_quality", "associated_entity_missing_evidence_fields", f"Validated associated entity is missing required evidence fields: {', '.join(missing_fields)}", "associated_entities", "validator/report builder did not preserve evidence metadata")
                continue

            entity_name = normalize_org_name(entity.get("name"))
            is_governing_entity = bool(
                governing_name
                and entity_name
                and governing_name == entity_name
            )

            if not is_governing_entity and entity.get("confidence_score", 0) < 0.7:
                add_check(checks, "warning", "associated_entity_quality", "associated_entity_below_threshold", "Validated associated entity is below the confidence threshold", "associated_entities", "validator should move low-confidence entities to fallback")

            if not is_governing_entity and str(entity.get("source_type", "")).lower() not in STRONG_ASSOCIATED_ENTITY_SOURCES:
                add_check(checks, "warning", "associated_entity_quality", "associated_entity_weak_source", "Validated associated entity lacks a strong official/government source", "associated_entities", "validator should move weak-source entities to fallback")

    fallback_entities = report_json.get("associated_entities_fallback", [])
    if fallback_entities:
        add_check(checks, "info", "associated_entity_quality", "associated_entities_fallback_present", "Fallback associated entities are present and excluded from the validated lead list", "associated_entities_fallback", "expected when only exploratory or weak-evidence entities were found")
    if "relationship_map" not in report_json:
        add_check(checks, "warning", "structural_presence", "missing_relationship_map", "relationship_map is missing from report JSON", "relationship_map", "report_builder omission")

    if profile.get("sanctioned_intake_total", "__missing__") in ["", None, "No data"]:
        add_check(checks, "warning", "fallback_ui_risks", "blank_sanctioned_intake", "Institution profile lacks sanctioned intake and may render blank", "institution_profile.sanctioned_intake_total", "builder/template fallback gap")

    if outcome.get("higher_studies_percent", None) == "":
        add_check(checks, "warning", "fallback_ui_risks", "empty_higher_studies_percent", "Empty higher_studies_percent can render as a stray percent sign", "outcome_strength.higher_studies_percent", "template percent rendering risk")

    if intelligence_json:
        opportunities = intelligence_json.get("banking_opportunity_indicators", [])
        missing_intake = profile.get("sanctioned_intake_total", "__missing__") in ["", None, "No data", "__missing__"]
        if missing_intake and opportunities and any(not item.get("inferred") for item in opportunities if isinstance(item, dict)):
            add_check(checks, "warning", "business_consistency", "opportunity_profile_mismatch", "Opportunity estimates exist while profile intake is missing or blank", "banking_opportunity_indicators", "intelligence fallback values may be undisclosed")

    if score_json:
        outcome_source = score_json.get("outcome_source")
        salary_estimated = score_json.get("salary_estimated")
        if outcome_source == "inferred" or salary_estimated not in [None, "", "N/A"]:
            if not report_json.get("outcome_strength", {}).get("median_salary_inferred") and not report_json.get("outcome_strength", {}).get("inference_note"):
                add_check(checks, "warning", "business_consistency", "missing_inference_disclosure", "Inferred outcome values are not disclosed in report payload", "outcome_strength", "report_builder omission")

    if baseline_report_json is None:
        add_check(checks, "info", "baseline_comparison", "baseline_report_missing", "No baseline report JSON available for comparison", "diff", "baseline artifact missing")

    if not baseline_intelligence_present:
        add_check(checks, "info", "baseline_comparison", "baseline_intelligence_missing", "No baseline intelligence JSON available; regenerated intelligence is treated as derived output", "intelligence", "baseline artifact not saved in original run")

    summary = {
        "error_count": sum(1 for item in checks if item["severity"] == "error"),
        "warning_count": sum(1 for item in checks if item["severity"] == "warning"),
        "info_count": sum(1 for item in checks if item["severity"] == "info"),
    }
    return checks, summary


def write_audit_markdown(audit, path):
    lines = []
    run = audit["run"]
    summary = audit["summary"]
    checks = audit["checks"]
    diff = audit["diff"]
    grouped = defaultdict(list)
    for item in checks:
        grouped[item["category"]].append(item)

    lines.append("# Phase 7 SAM Audit Summary")
    lines.append("")
    lines.append("## Run metadata")
    lines.append(f"- Institution: {run['institution_name']}")
    lines.append(f"- Mode: {run['mode']}")
    lines.append(f"- Source run dir: {run['source_run_dir']}")
    lines.append(f"- Timestamp: {run['timestamp']}")
    lines.append("")
    lines.append("## Source files used")
    for label, file_path in audit["source_files"].items():
        lines.append(f"- {label}: {file_path}")
    lines.append("")
    lines.append("## Output files written")
    for label, file_path in audit["output_files"].items():
        lines.append(f"- {label}: {file_path}")
    lines.append("")
    lines.append("## Summary counts")
    lines.append(f"- Errors: {summary['error_count']}")
    lines.append(f"- Warnings: {summary['warning_count']}")
    lines.append(f"- Info: {summary['info_count']}")
    lines.append("")
    lines.append("## Findings by category")
    for category in sorted(grouped):
        lines.append(f"### {category}")
        for item in grouped[category]:
            detail = f"- [{item['severity'].upper()}] {item['message']}"
            if item.get("path"):
                detail += f" ({item['path']})"
            if item.get("cause_hint"):
                detail += f" -- {item['cause_hint']}"
            lines.append(detail)
        lines.append("")
    lines.append("## Diff summary")
    lines.append(f"- Missing fields: {len(diff['missing_fields'])}")
    lines.append(f"- Changed values: {len(diff['changed_values'])}")
    lines.append(f"- New fields: {len(diff['new_fields'])}")
    if diff["missing_fields"]:
        lines.append("- Missing field paths:")
        for item in diff["missing_fields"]:
            lines.append(f"  - {item}")
    if diff["changed_values"]:
        lines.append("- Changed values:")
        for item in diff["changed_values"]:
            lines.append(f"  - {item['path']}: baseline={item['baseline']} regenerated={item['regenerated']}")
    if diff["new_fields"]:
        lines.append("- New field paths:")
        for item in diff["new_fields"]:
            lines.append(f"  - {item}")
    lines.append("")
    lines.append("## Recommended fix buckets")
    for bucket in RECOMMENDED_FIX_BUCKETS:
        lines.append(f"- {bucket}")

    save_text(path, "\n".join(lines) + "\n")


def write_manifest(path, manifest):
    save_json(path, manifest)


def derive_institution_name(run_dir, report_json=None, validated_json=None):
    if report_json:
        header = report_json.get("header", {})
        if header.get("institution_name"):
            return header["institution_name"]
    if validated_json:
        profile = validated_json.get("institution_profile", {})
        if profile.get("institution_name"):
            return profile["institution_name"]
    return run_dir.name


def run_render_only(run_dir):
    source_files = {}
    report_path, report_json = read_required_json(run_dir, "06_final_report.json")
    source_files["baseline_report"] = str(report_path)
    institution_name = derive_institution_name(run_dir, report_json=report_json)
    return {
        "institution_name": institution_name,
        "report_json": report_json,
        "intelligence_json": None,
        "validated_json": None,
        "score_json": None,
        "baseline_report_json": report_json,
        "baseline_intelligence_present": False,
        "source_files": source_files,
    }


def run_rebuild_report(run_dir):
    source_files = {}
    validated_path, validated_json = read_required_json(run_dir, "04_validated.json")
    old_validated = validated_json
    score_path, score_json = read_required_json(run_dir, "05_score.json")
    source_files["validated"] = str(validated_path)
    source_files["score"] = str(score_path)

    baseline_report_json = None
    baseline_report_path = run_dir / "06_final_report.json"
    if baseline_report_path.exists():
        baseline_report_json = load_json(baseline_report_path)
        source_files["baseline_report"] = str(baseline_report_path)

    # Re-apply current validator rules so rebuilds from saved runs pick up
    # associated-entity normalization changes without requiring a full re-parse.
    validated_json = validate_data(validated_json, debug=True, old_validated=old_validated)

    intelligence_json = generate_intelligence(validated_json, score_json, debug=True)
    report_json = build_report(validated_json, score_json, intelligence_json, debug=True)
    institution_name = derive_institution_name(run_dir, report_json=report_json, validated_json=validated_json)

    return {
        "institution_name": institution_name,
        "report_json": report_json,
        "intelligence_json": intelligence_json,
        "validated_json": validated_json,
        "score_json": score_json,
        "baseline_report_json": baseline_report_json,
        "baseline_intelligence_present": False,
        "source_files": source_files,
    }


def run_revalidate(run_dir):
    source_files = {}
    parsed_path, parsed_json = read_required_json(run_dir, "03_parsed.json")
    source_files["parsed"] = str(parsed_path)

    baseline_report_json = None
    baseline_report_path = run_dir / "06_final_report.json"
    if baseline_report_path.exists():
        baseline_report_json = load_json(baseline_report_path)
        source_files["baseline_report"] = str(baseline_report_path)

    validated_json = validate_data(parsed_json, debug=True)
    score_json = compute_final_score(validated_json, debug=True)
    intelligence_json = generate_intelligence(validated_json, score_json, debug=True)
    report_json = build_report(validated_json, score_json, intelligence_json, debug=True)
    institution_name = derive_institution_name(run_dir, report_json=report_json, validated_json=validated_json)

    return {
        "institution_name": institution_name,
        "report_json": report_json,
        "intelligence_json": intelligence_json,
        "validated_json": validated_json,
        "score_json": score_json,
        "baseline_report_json": baseline_report_json,
        "baseline_intelligence_present": False,
        "source_files": source_files,
    }


def execute_mode(mode, run_dir):
    if mode == "render-only":
        return run_render_only(run_dir)
    if mode == "revalidate":
        return run_revalidate(run_dir)
    return run_rebuild_report(run_dir)


def main():
    args = parse_args()
    run_dir = Path(args.run_dir).resolve()
    output_dir = Path(args.output_dir).resolve()

    if not run_dir.exists():
        raise FileNotFoundError(f"Run directory not found: {run_dir}")

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    print(f"[HARNESS] Mode: {args.mode}")
    print(f"[HARNESS] Source run: {run_dir}")
    print(f"[HARNESS] Output dir: {output_dir}")

    result = execute_mode(args.mode, run_dir)
    institution_name = result["institution_name"]
    output_paths = build_output_paths(institution_name, timestamp, output_dir, args.mode)

    print("[HARNESS] Rendering HTML")
    rendered_html_path = render_dashboard(result["report_json"], str(output_paths["html"]), debug=True)

    output_files = {"html": str(rendered_html_path)}
    if result["report_json"] is not None and args.mode != "render-only":
        save_json(output_paths["report_json"], result["report_json"])
        output_files["report_json"] = str(output_paths["report_json"])
    if result["intelligence_json"] is not None:
        save_json(output_paths["intelligence_json"], result["intelligence_json"])
        output_files["intelligence_json"] = str(output_paths["intelligence_json"])
    if args.mode == "revalidate":
        save_json(output_paths["validated_json"], result["validated_json"])
        save_json(output_paths["score_json"], result["score_json"])
        output_files["validated_json"] = str(output_paths["validated_json"])
        output_files["score_json"] = str(output_paths["score_json"])

    diff = compare_dicts(result["baseline_report_json"], result["report_json"]) if result["baseline_report_json"] else {"missing_fields": [], "changed_values": [], "new_fields": []}
    checks, summary = run_audit_checks(
        report_json=result["report_json"],
        intelligence_json=result["intelligence_json"],
        validated_json=result["validated_json"],
        score_json=result["score_json"],
        baseline_report_json=result["baseline_report_json"],
        baseline_intelligence_present=result["baseline_intelligence_present"],
    )

    audit = {
        "run": {
            "institution_name": institution_name,
            "mode": args.mode,
            "source_run_dir": str(run_dir),
            "timestamp": timestamp,
        },
        "source_files": result["source_files"],
        "output_files": output_files,
        "summary": summary,
        "checks": checks,
        "diff": diff,
    }
    save_json(output_paths["audit_json"], audit)
    write_audit_markdown(audit, output_paths["audit_md"])
    output_files["audit_json"] = str(output_paths["audit_json"])
    output_files["audit_md"] = str(output_paths["audit_md"])

    manifest = {
        "timestamp": timestamp,
        "institution_name": institution_name,
        "mode": args.mode,
        "source_run_dir": str(run_dir),
        "input_files": result["source_files"],
        "output_files": output_files,
        "baseline_intelligence_present": result["baseline_intelligence_present"],
    }
    write_manifest(output_paths["manifest_json"], manifest)
    output_files["manifest_json"] = str(output_paths["manifest_json"])

    print("[HARNESS] Completed")
    print(f"[HARNESS] HTML: {rendered_html_path}")
    print(f"[HARNESS] Audit JSON: {output_paths['audit_json']}")
    print(f"[HARNESS] Audit MD: {output_paths['audit_md']}")


if __name__ == "__main__":
    main()
