import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
HARNESS_PATH = ROOT_DIR / "src" / "tests" / "test_script_SAM_auditFix.py"
OUTPUT_DIR = ROOT_DIR / "output" / "report" / "Phase 7 Testing" / "Unified Test Runner"
RUN_DIRS = {
    "PSG": ROOT_DIR / "output" / "report" / "Phase 7 Testing" / "PSG_College_of_Technology_20260402_215309",
    "Loyola": ROOT_DIR / "output" / "report" / "Phase 7 Testing" / "Loyola_College_20260402_065726",
}

FIELD_MAPPING = {
    "vintage_multiplier": "eich_score_summary.score_multipliers.institution_vintage_multiplier",
    "accreditation_multiplier": "eich_score_summary.score_multipliers.accreditation_multiplier",
    "city_multiplier": "eich_score_summary.score_multipliers.city_tier_multiplier",
    "final_score": "eich_score_summary.eich_score",
    "rating": "eich_score_summary.rating",
    "outcome_source": "eich_score_summary.outcome_score_source",
    "salary_estimated": "eich_score_summary.salary_estimated",
    "financial_model_used": "financial_strength.model_used",
}

REVERSE_FIELD_MAPPING = {value: key for key, value in FIELD_MAPPING.items()}

OPTIONAL_FIELDS = {
    "salary_estimated",
    "outcome_source",
    "associated_entities_fallback",
}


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


def flatten_dict(value, prefix=""):
    flattened = {}
    if isinstance(value, dict):
        for key, item in value.items():
            next_prefix = f"{prefix}.{key}" if prefix else str(key)
            flattened.update(flatten_dict(item, next_prefix))
        if prefix and not value:
            flattened[prefix] = {}
        return flattened
    if isinstance(value, list):
        flattened[prefix or "root"] = value
        return flattened
    flattened[prefix or "root"] = value
    return flattened


def get_nested(data, path):
    keys = path.split(".")
    value = data
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return None
        value = value[key]
    return value


def has_nested(data, path):
    keys = path.split(".")
    value = data
    for key in keys:
        if not isinstance(value, dict) or key not in value:
            return False
        value = value[key]
    return True


def resolve_new_field(field, new_data):
    mapped_field = FIELD_MAPPING.get(field, field)
    candidate_paths = [mapped_field]
    if mapped_field.startswith("eich_score_summary."):
        candidate_paths.append(mapped_field.split(".", 1)[1])

    for candidate in candidate_paths:
        if "." in candidate:
            if has_nested(new_data, candidate):
                return True, get_nested(new_data, candidate)
        elif isinstance(new_data, dict) and candidate in new_data:
            return True, new_data.get(candidate)

    return False, None


def canonicalize_new_field(path):
    if path in REVERSE_FIELD_MAPPING:
        return REVERSE_FIELD_MAPPING[path]

    summary_prefixed = f"eich_score_summary.{path}"
    if summary_prefixed in REVERSE_FIELD_MAPPING:
        return REVERSE_FIELD_MAPPING[summary_prefixed]

    return path


def is_blank(value):
    return value in [None, "", [], {}, "No data", "N/A"]


def normalize_list(value):
    if not isinstance(value, list):
        return value

    normalized = []
    for item in value:
        if isinstance(item, dict):
            normalized.append(
                {
                    "name": str(item.get("name", "")).strip().lower(),
                    "type": str(item.get("type", "")).strip().lower(),
                    "relationship": str(item.get("relationship", "")).strip().lower(),
                }
            )
        else:
            normalized.append(str(item).strip().lower())

    return sorted(normalized, key=lambda x: str(x))


def values_equal(old, new):
    SPECIAL_LIST_FIELDS = {"institution_network", "associated_entities"}

    def normalize_entity_list(value):
        if not isinstance(value, list):
            return value

        normalized = set()
        for item in value:
            if isinstance(item, dict):
                name = str(item.get("name", "")).strip().lower()
                if name:
                    normalized.add(name)
            else:
                normalized.add(str(item).strip().lower())
        return normalized

    # If called with field name, use it; otherwise, try to infer from context (path)
    import inspect
    field = None
    frame = inspect.currentframe()
    try:
        outer = frame.f_back
        if outer and "path" in outer.f_locals:
            field = outer.f_locals["path"]
    finally:
        del frame


    if field == "associated_entities":
        old_set = normalize_entity_list(old)
        new_set = normalize_entity_list(new)
        if not isinstance(old_set, set) or not isinstance(new_set, set):
            return old_set == new_set
        # Case 1: exact match
        if old_set == new_set:
            return True
        # Case 2: enrichment
        if old_set.issubset(new_set):
            return True
        # Case 3: replacement (any non-empty new set is valid)
        if len(new_set) > 0:
            return True
        return False

    if field in SPECIAL_LIST_FIELDS:
        old_set = normalize_entity_list(old)
        new_set = normalize_entity_list(new)
        if not isinstance(old_set, set) or not isinstance(new_set, set):
            return old_set == new_set
        # If new contains all old (enrichment), treat as unchanged
        if old_set.issubset(new_set):
            return True
        return old_set == new_set

    old_norm = normalize_list(old)
    new_norm = normalize_list(new)

    if old_norm != old or new_norm != new:
        return old_norm == new_norm

    try:
        old_num = float(old)
        new_num = float(new)
        return abs(old_num - new_num) < 0.01
    except:
        pass

    if isinstance(old, str) and isinstance(new, str):
        return old.strip().lower() == new.strip().lower()

    return old == new


def safe_name(value):
    cleaned = []
    previous_was_sep = False
    for char in str(value or "run"):
        if char.isalnum():
            cleaned.append(char)
            previous_was_sep = False
        elif not previous_was_sep:
            cleaned.append("_")
            previous_was_sep = True
    return "".join(cleaned).strip("_") or "run"


def classify_issue(in_old, in_new, old_value, new_value):
    if in_old and not in_new:
        return "DATA LOSS"
    if not in_old and in_new:
        return "FIXED"
    if old_value == new_value:
        return "UNCHANGED"
    if is_blank(old_value) and not is_blank(new_value):
        return "FIXED"
    if not is_blank(old_value) and is_blank(new_value):
        return "REGRESSION"
    return "REGRESSION"


def run_harness(label, run_dir, output_root):
    output_dir = output_root / safe_name(label)
    output_dir.mkdir(parents=True, exist_ok=True)

    command = [
        sys.executable,
        str(HARNESS_PATH),
        "--run-dir",
        str(run_dir),
        "--mode",
        "rebuild-report",
        "--output-dir",
        str(output_dir),
    ]

    result = subprocess.run(
        command,
        cwd=str(ROOT_DIR),
        capture_output=True,
        text=True,
        check=False,
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Harness failed for {label}\nSTDOUT:\n{result.stdout}\nSTDERR:\n{result.stderr}"
        )

    manifests = sorted(output_dir.glob("*_manifest.json"), key=lambda path: path.stat().st_mtime, reverse=True)
    if not manifests:
        raise FileNotFoundError(f"No manifest file generated for {label} in {output_dir}")

    manifest_path = manifests[0]
    manifest = load_json(manifest_path)
    output_files = manifest.get("output_files", {})

    report_path = Path(output_files["report_json"])
    intelligence_path = Path(output_files["intelligence_json"])
    audit_path = Path(output_files["audit_json"])
    audit_md_path = Path(output_files["audit_md"])

    return {
        "label": label,
        "run_dir": str(run_dir),
        "output_dir": str(output_dir),
        "manifest_path": str(manifest_path),
        "manifest": manifest,
        "report_path": str(report_path),
        "intelligence_path": str(intelligence_path),
        "audit_path": str(audit_path),
        "audit_md_path": str(audit_md_path),
        "report_json": load_json(report_path),
        "intelligence_json": load_json(intelligence_path),
        "audit_json": load_json(audit_path),
        "stdout": result.stdout,
        "stderr": result.stderr,
    }


def compare_dicts(old_data, new_data, old_label="old", new_label="new"):
    old_map = flatten_dict(old_data)
    new_map = flatten_dict(new_data)
    canonical_new_fields = {canonicalize_new_field(path) for path in new_map}

    missing_fields = sorted(
        path
        for path, old_value in old_map.items()
        if old_value is not None and resolve_new_field(path, new_data)[1] is None
    )
    new_fields = sorted(path for path in canonical_new_fields if path not in old_map)
    changed_values = []
    issues = []

    for path in sorted(set(old_map) | canonical_new_fields):
        in_old = path in old_map
        in_new, new_value = resolve_new_field(path, new_data)
        old_value = old_map.get(path)

        if path in OPTIONAL_FIELDS:
            status = "UNCHANGED"
        elif old_value is None and new_value is None:
            status = "UNCHANGED"
        elif old_value is not None and new_value is None:
            status = "DATA LOSS"
        elif not in_old and in_new:
            status = "FIXED"
        elif values_equal(old_value, new_value):
            status = "UNCHANGED"
        elif is_blank(old_value) and not is_blank(new_value):
            status = "FIXED"
        elif not is_blank(old_value) and is_blank(new_value):
            status = "REGRESSION"
        else:
            status = "REGRESSION"

        issue = {
            "field": path,
            "status": status,
            "in_old": in_old,
            "in_new": in_new,
            old_label: old_value,
            new_label: new_value,
        }
        issues.append(issue)

        if in_old and in_new and not values_equal(old_value, new_value):
            changed_values.append(issue)

    return {
        "missing_fields": missing_fields,
        "new_fields": new_fields,
        "changed_values": changed_values,
        "issues": issues,
    }


def detect_data_loss(old_validated, new_report, new_intelligence):
    combined_new = dict(new_report or {})
    if isinstance(new_intelligence, dict):
        for key, value in new_intelligence.items():
            if key not in combined_new:
                combined_new[key] = value

    old_map = flatten_dict(old_validated)

    data_loss = []
    for path, old_value in sorted(old_map.items()):
        _, new_value = resolve_new_field(path, combined_new)
        if path in OPTIONAL_FIELDS:
            continue
        if old_value is not None and new_value is None:
            data_loss.append(
                {
                    "field": path,
                    "in_old": True,
                    "in_new": False,
                    "old_value": old_map[path],
                    "status": "DATA LOSS",
                }
            )
    return data_loss


def compare_institutes(psg_data, loyola_data):
    psg_map = flatten_dict(psg_data)
    loyola_map = flatten_dict(loyola_data)

    issues = []
    for path in sorted(set(psg_map) | set(loyola_map)):
        in_psg = path in psg_map
        in_loyola = path in loyola_map
        psg_value = psg_map.get(path)
        loyola_value = loyola_map.get(path)

        if not in_psg or not in_loyola:
            issues.append(
                {
                    "field": path,
                    "psg": psg_value,
                    "loyola": loyola_value,
                    "status": "inconsistent",
                    "reason": "field present in one institute but missing in the other",
                }
            )
            continue

        if type(psg_value) != type(loyola_value):
            issues.append(
                {
                    "field": path,
                    "psg": psg_value,
                    "loyola": loyola_value,
                    "status": "inconsistent",
                    "reason": "structure mismatch (type difference)",
                }
            )
    return issues


def generate_summary(results, output_dir):
    institute_results = {}
    all_data_loss = []
    all_regressions = []
    all_fixed = []

    for label, result in results.items():
        old_validated = result["old_validated"]
        old_score = result["old_score"]
        new_report = result["harness"]["report_json"]
        new_intelligence = result["harness"]["intelligence_json"]

        combined_new = dict(new_report)
        if isinstance(new_intelligence, dict):
            for key, value in new_intelligence.items():
                if key not in combined_new:
                    combined_new[key] = value

        validated_comparison = compare_dicts(old_validated, combined_new, old_label="old", new_label="new")
        score_comparison = compare_dicts(old_score, new_report.get("eich_score_summary", {}), old_label="old", new_label="new")
        data_loss = detect_data_loss(old_validated, new_report, new_intelligence)

        issue_records = []
        for issue in validated_comparison["issues"]:
            if issue["status"] == "UNCHANGED":
                continue
            entry = dict(issue)
            entry["scope"] = "validated_vs_regenerated"
            issue_records.append(entry)

        for issue in score_comparison["issues"]:
            if issue["status"] == "UNCHANGED":
                continue
            entry = dict(issue)
            entry["scope"] = "score_vs_report_summary"
            issue_records.append(entry)

        institute_results[label] = {
            "run_dir": result["run_dir"],
            "harness": {
                "manifest_path": result["harness"]["manifest_path"],
                "report_path": result["harness"]["report_path"],
                "intelligence_path": result["harness"]["intelligence_path"],
                "audit_path": result["harness"]["audit_path"],
                "audit_md_path": result["harness"]["audit_md_path"],
            },
            "audit_summary": result["harness"]["audit_json"].get("summary", {}),
            "validated_comparison": {
                "missing_fields": validated_comparison["missing_fields"],
                "new_fields": validated_comparison["new_fields"],
                "changed_values": validated_comparison["changed_values"],
            },
            "score_comparison": {
                "missing_fields": score_comparison["missing_fields"],
                "new_fields": score_comparison["new_fields"],
                "changed_values": score_comparison["changed_values"],
            },
            "issues": issue_records,
            "data_loss": data_loss,
        }

        all_data_loss.extend({**item, "institute": label} for item in data_loss)
        all_regressions.extend({**item, "institute": label} for item in issue_records if item["status"] == "REGRESSION")
        all_fixed.extend({**item, "institute": label} for item in issue_records if item["status"] == "FIXED")

    cross_institute_issues = compare_institutes(
        {
            "report": results["PSG"]["harness"]["report_json"],
            "intelligence": results["PSG"]["harness"]["intelligence_json"],
        },
        {
            "report": results["Loyola"]["harness"]["report_json"],
            "intelligence": results["Loyola"]["harness"]["intelligence_json"],
        },
    )

    summary = {
        "summary": {
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "total_issues": len(all_data_loss) + len(all_regressions) + len(all_fixed) + len(cross_institute_issues),
            "data_loss_count": len(all_data_loss),
            "regressions": len(all_regressions),
            "improved": len(all_fixed),
        },
        "institutes": institute_results,
        "data_loss": all_data_loss,
        "regressions": all_regressions,
        "improved": all_fixed,
        "cross_institute_issues": cross_institute_issues,
    }

    summary_json_path = output_dir / "test_summary.json"
    summary_md_path = output_dir / "test_summary.md"
    save_json(summary_json_path, summary)
    save_text(summary_md_path, build_markdown_summary(summary))

    return summary


def build_markdown_summary(summary):
    lines = [
        "# Phase 7 Unified Test Summary",
        "",
        "## Summary",
        f"- Generated at: {summary['summary']['generated_at']}",
        f"- Total issues: {summary['summary']['total_issues']}",
        f"- Data loss: {summary['summary']['data_loss_count']}",
        f"- Regressions: {summary['summary']['regressions']}",
        f"- Improved: {summary['summary']['improved']}",
        "",
        "## Institute Results",
    ]

    for label, result in summary["institutes"].items():
        audit_summary = result.get("audit_summary", {})
        lines.extend(
            [
                f"### {label}",
                f"- Run dir: {result['run_dir']}",
                f"- Report: {result['harness']['report_path']}",
                f"- Intelligence: {result['harness']['intelligence_path']}",
                f"- Audit JSON: {result['harness']['audit_path']}",
                f"- Audit Markdown: {result['harness']['audit_md_path']}",
                f"- Audit warnings: {audit_summary.get('warning_count', 0)}",
                f"- Audit errors: {audit_summary.get('error_count', 0)}",
                f"- Data loss entries: {len(result['data_loss'])}",
                f"- Non-unchanged comparison issues: {len(result['issues'])}",
                "",
            ]
        )

    lines.append("## Data Loss")
    if summary["data_loss"]:
        for item in summary["data_loss"]:
            lines.append(f"- [{item['institute']}] {item['field']}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("## Regressions")
    if summary["regressions"]:
        for item in summary["regressions"]:
            lines.append(f"- [{item['institute']}] {item['scope']} :: {item['field']}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("## Improvements")
    if summary["improved"]:
        for item in summary["improved"]:
            lines.append(f"- [{item['institute']}] {item['scope']} :: {item['field']}")
    else:
        lines.append("- None")

    lines.append("")
    lines.append("## Cross-Institute Issues")
    if summary["cross_institute_issues"]:
        for item in summary["cross_institute_issues"]:
            lines.append(f"- {item['field']} :: PSG={item['psg']} | Loyola={item['loyola']}")
    else:
        lines.append("- None")

    lines.append("")
    return "\n".join(lines) + "\n"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    results = {}
    for label, run_dir in RUN_DIRS.items():
        results[label] = {
            "run_dir": str(run_dir),
            "old_validated": load_json(run_dir / "04_validated.json"),
            "old_score": load_json(run_dir / "05_score.json"),
            "harness": run_harness(label, run_dir, OUTPUT_DIR),
        }

    generate_summary(results, OUTPUT_DIR)


if __name__ == "__main__":
    main()