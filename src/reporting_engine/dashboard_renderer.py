from pathlib import Path
from datetime import datetime
from jinja2 import Environment, FileSystemLoader


BASE_DIR = Path(__file__).resolve().parents[2]
REPORT_BASE_DIR = BASE_DIR / "output" / "report" / "Phase 7 Testing"
SIMPLE_REPORTS_DIR = BASE_DIR / "reports"


class DashboardRenderer:
    def __init__(self, template_dir="templates"):
        self.env = Environment(
            loader=FileSystemLoader(template_dir),
            autoescape=True
        )

    def render_report(self, report_data: dict, output_path: Path):
        template = self.env.get_template("EICH_template.html")
        html_output = template.render(**report_data)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_output)

        return output_path


def render_dashboard(report_json, output_path, **kwargs):

    debug = kwargs.get("debug", False)

    renderer = DashboardRenderer()

    header = report_json.get("header", {})
    institution_name = header.get("institution_name", "institution")

    # -----------------------------
    # PRIMARY OUTPUT PATH (unchanged)
    # -----------------------------
    requested_path = Path(output_path)

    if requested_path.parent != Path("."):
        output_dir = requested_path.parent
    else:
        output_dir = REPORT_BASE_DIR

    output_dir.mkdir(parents=True, exist_ok=True)

    if str(output_path).endswith(".html"):
        file_name = requested_path.name
    else:
        safe_name = institution_name.replace(" ", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        file_name = f"EICH_{safe_name}_{timestamp}.html"

    output_path = output_dir / file_name

    # -----------------------------
    # PRIMARY RENDER
    # -----------------------------
    renderer.render_report(report_json, output_path)

    print(f"[RENDERER] HTML saved at: {output_path}")

    # ---------------------------------------------------
    # SIMPLE SECOND COPY → /reports/
    # ---------------------------------------------------
    SIMPLE_REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    second_copy_path = SIMPLE_REPORTS_DIR / file_name

    renderer.render_report(report_json, second_copy_path)

    if debug:
        print(f"[DASHBOARD] Simple copy saved at: {second_copy_path}")

    return output_path