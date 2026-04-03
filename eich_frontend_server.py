import json
import os
import re
import shutil
import subprocess
import sys
import threading
import uuid
import webbrowser
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, request, send_file


PROJECT_ROOT = Path(__file__).resolve().parent
REPORTS_DIR = PROJECT_ROOT / "reports"
PHASE7_REPORT_DIR = PROJECT_ROOT / "output" / "report" / "Phase 7 Testing"
DEBUG_ROOT = PROJECT_ROOT / "output" / "debug"

CITY_OPTIONS = [
    "Bengaluru",
    "Chennai",
    "Cochin",
    "Coimbatore",
    "Delhi",
    "Hyderabad",
    "Kolkata",
    "Mumbai",
]
CITY_SET = set(CITY_OPTIONS)
INSTITUTE_HINT_RE = re.compile(r"\b(college|university|institute|school|academy|campus|polytechnic)\b", re.I)
SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9]+")
ALLOWED_NAME_RE = re.compile(r"^[A-Za-z0-9 '&,.\-()]+$")
BAD_TOKENS_RE = re.compile(
    r"\b(script|select|union|drop|insert|delete|update|alter|truncate|exec|xp_|cmd|powershell|curl|wget|http|www)\b",
    re.I,
)

STAGE_OUTPUTS = [
    "01_identifier.json",
    "02_raw_extractor.txt",
    "03_parsed.json",
    "04_validated.json",
    "05_score.json",
    "06_final_report.json",
]

app = Flask(__name__)

JOBS = {}
JOBS_LOCK = threading.Lock()
LAST_PAYLOAD = None
LAST_PAYLOAD_LOCK = threading.Lock()


def clean_text(value):
    return re.sub(r"\s+", " ", str(value or "")).strip()


def sanitize_institution_name(value):
    cleaned = SAFE_NAME_RE.sub("_", clean_text(value)).strip("_")
    return cleaned[:80] or "unknown_institution"


def append_line(job_id, line):
    try:
        text = str(line).rstrip("\r\n")
        upper = text.upper()

        # --- ALLOW ONLY THESE ---
        if not (
            upper.startswith("[INFO]")
            or upper.startswith("[PIPELINE]")
            or upper.startswith("[SUCCESS]")
            or upper.startswith("[ERROR]")
            or "[CONTRACT" in upper
        ):
            return

        # --- BLOCK NOISY CONTENT ---
        if (
            "RAW GEMINI" in upper
            or "[DEBUG]" in upper
            or "{" in text
            or "}" in text
            or "\"" in text
        ):
            return

        # --- APPEND CLEAN LINE ---
        with JOBS_LOCK:
            if job_id in JOBS:
                JOBS[job_id]["lines"].append(text)

    except Exception:
        pass

def mark_done(job_id, report_path):
    with JOBS_LOCK:
        if job_id in JOBS:
            JOBS[job_id]["done"] = True
            JOBS[job_id]["report_path"] = report_path


def validation_result(valid, status, message, warnings=None, errors=None):
    return {
        "valid": bool(valid),
        "status": status,
        "message": message,
        "warnings": warnings or [],
        "errors": errors or [],
    }


def validate_inputs(institution_name, city):
    warnings = []
    errors = []

    name = clean_text(institution_name)
    selected_city = clean_text(city)

    try:
        if not selected_city or selected_city not in CITY_SET:
            errors.append("Please select a valid city from the dropdown.")

        if len(name) < 3 or len(name) > 120:
            errors.append("Institute name must be between 3 and 120 characters.")

        if not re.search(r"[A-Za-z]", name):
            errors.append("Institute name must contain alphabets.")

        if name and not ALLOWED_NAME_RE.fullmatch(name):
            errors.append("Institute name contains unsupported characters.")

        if BAD_TOKENS_RE.search(name):
            errors.append("Institute name contains blocked keywords.")

        if name and not INSTITUTE_HINT_RE.search(name):
            warnings.append("Name looks unusual. Proceeding with caution.")

    except Exception as exc:
        errors.append(f"Validation failed safely: {exc}")

    if errors:
        return validation_result(False, "error", errors[0], warnings=warnings, errors=errors)

    if warnings:
        return validation_result(True, "warning", "Ready to scan", warnings=warnings, errors=[])

    return validation_result(True, "ok", "Ready to scan", warnings=[], errors=[])


def get_latest_report_simple():
    base = REPORTS_DIR

    print("[DEBUG] Absolute reports path:", base)

    if not base.exists():
        print("[DEBUG] Reports folder NOT found")
        return None

    html_files = list(base.glob("*.html"))

    print("[DEBUG] Files found:", html_files)

    if not html_files:
        return None

    latest = max(html_files, key=lambda f: f.stat().st_mtime)

    print("[DEBUG] Latest file:", latest)

    return str(latest.resolve())


def find_latest_run_dir(after_ts=None):
    if not PHASE7_REPORT_DIR.exists():
        return None

    candidate_dirs = []
    for path in PHASE7_REPORT_DIR.iterdir():
        if not path.is_dir():
            continue
        if not any((path / stage).exists() for stage in STAGE_OUTPUTS):
            continue
        try:
            mtime = path.stat().st_mtime
        except OSError:
            continue
        if after_ts is not None and mtime + 2 < after_ts:
            continue
        candidate_dirs.append(path)

    if not candidate_dirs:
        return None

    return max(candidate_dirs, key=lambda item: item.stat().st_mtime)


def copy_debug_outputs(institution_name, run_dir):
    if run_dir is None or not run_dir.exists():
        return None, []

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    target_dir = DEBUG_ROOT / sanitize_institution_name(institution_name) / timestamp
    target_dir.mkdir(parents=True, exist_ok=False)

    copied = []
    for filename in STAGE_OUTPUTS:
        source = run_dir / filename
        if not source.exists():
            continue
        destination = target_dir / filename
        shutil.copy2(source, destination)
        copied.append(str(destination))

    return target_dir, copied


def resolve_report_path(run_dir, snapshot_lines):
    report_path = get_latest_report_simple()
    if report_path:
        return report_path

    if run_dir and run_dir.exists():
        html_files = list(run_dir.glob("*.html"))
        if html_files:
            latest = max(html_files, key=lambda item: item.stat().st_mtime)
            return str(latest.resolve())

    report_regex = re.compile(r"([A-Za-z]:\\[^\r\n]*?\.html|[^\s\"']+\.html)")
    for line in reversed(snapshot_lines[-30:]):
        match = report_regex.search(line)
        if not match:
            continue
        candidate = Path(match.group(1).strip().strip('"'))
        if not candidate.is_absolute():
            candidate = (PROJECT_ROOT / candidate).resolve()
        if candidate.exists():
            return str(candidate)

    return None


def run_pipeline_job(job_id, institution_name, city, debug):
    cmd = [
        sys.executable,
        "-u",
        "-m",
        "src.main.eich_main",
        "--institution",
        institution_name,
        "--city",
        city,
    ]

    if debug:
        cmd.append("--debug")

    append_line(job_id, f"[INFO] Running: {' '.join(cmd)}")
    append_line(job_id, f"[INFO] Debug mode: {'ON' if debug else 'OFF'}")

    process = None
    started_at = datetime.now().timestamp()

    try:
        process = subprocess.Popen(
            cmd,
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            bufsize=1,
        )

        if process.stdout is not None:
            for line in process.stdout:
                append_line(job_id, line)

        exit_code = process.wait()
        append_line(job_id, f"[INFO] Pipeline exit code: {exit_code}")

        run_dir = find_latest_run_dir(after_ts=started_at)
        if run_dir:
            append_line(job_id, f"[INFO] Pipeline run directory: {run_dir}")
        else:
            append_line(job_id, "[WARNING] Could not identify pipeline run directory.")

        if debug:
            debug_dir, copied_files = copy_debug_outputs(institution_name, run_dir)
            if debug_dir:
                append_line(job_id, f"[INFO] Debug archive created: {debug_dir}")
                for copied in copied_files:
                    append_line(job_id, f"[INFO] Copied: {copied}")
            else:
                append_line(job_id, "[WARNING] Debug archive skipped because run outputs were not found.")

        with JOBS_LOCK:
            snapshot_lines = list(JOBS.get(job_id, {}).get("lines", []))

        report_path = resolve_report_path(run_dir, snapshot_lines)
        append_line(job_id, f"[DEBUG] detected report_path: {report_path}")

        if exit_code == 0:
            append_line(job_id, "[SUCCESS] Pipeline finished successfully")
        else:
            append_line(job_id, f"[ERROR] Pipeline exited with code {exit_code}")

        if report_path:
            append_line(job_id, f"[SUCCESS] Report detected: {report_path}")
        else:
            append_line(job_id, "[WARNING] Report path could not be detected.")

        mark_done(job_id, report_path)

    except Exception as exc:
        append_line(job_id, f"[ERROR] {exc}")
        mark_done(job_id, None)
        if process and process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass


def page_html():
    city_html = "".join(f'<option value="{city}">{city}</option>' for city in CITY_OPTIONS)
    city_json = json.dumps(CITY_OPTIONS)

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EICH - Scan &amp; Meet | Local Testing Console</title>
<style>
:root {{
    --bg: #050505;
    --panel: #0d0d0d;
    --panel-2: #141414;
    --border: #2a2a2a;
    --border-soft: #3a3a3a;
    --text: #f5f5f5;
    --muted: #a3a3a3;
    --green: #16a34a;
    --green-soft: #86efac;
    --red: #ef4444;
    --red-soft: #fca5a5;
    --yellow: #facc15;
    --blue: #93c5fd;
}}
* {{ box-sizing: border-box; }}
body {{
    margin: 0;
    min-height: 100vh;
    background: radial-gradient(circle at top, #121212 0%, var(--bg) 45%);
    color: var(--text);
    font-family: Arial, Helvetica, sans-serif;
}}
.wrap {{
    max-width: 1100px;
    margin: 0 auto;
    padding: 32px 20px 40px;
}}
.card {{
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 18px;
    padding: 24px;
    box-shadow: 0 18px 60px rgba(0, 0, 0, 0.35);
}}
.title {{
    margin: 0 0 8px;
    font-size: 28px;
}}
.subtitle {{
    margin: 0 0 22px;
    color: var(--muted);
    font-size: 14px;
}}
.grid {{
    display: grid;
    grid-template-columns: 2fr 1fr;
    gap: 16px;
}}
.field label {{
    display: block;
    margin-bottom: 8px;
    color: #d4d4d4;
    font-size: 14px;
}}
input[type=text], select {{
    width: 100%;
    padding: 14px;
    background: var(--panel-2);
    color: var(--text);
    border: 1px solid var(--border-soft);
    border-radius: 12px;
    font-size: 16px;
    outline: none;
}}
input.valid, select.valid {{
    border-color: var(--green);
}}
input.invalid, select.invalid {{
    border-color: var(--red);
}}
.field-message {{
    min-height: 20px;
    margin-top: 8px;
    font-size: 13px;
    color: var(--muted);
}}
.field-message.info {{
    color: var(--blue);
}}
.field-message.success {{
    color: var(--green-soft);
}}
.field-message.warning {{
    color: var(--yellow);
}}
.field-message.error {{
    color: var(--red-soft);
}}
.row {{
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    margin-top: 18px;
}}
.check {{
    display: inline-flex;
    align-items: center;
    gap: 8px;
    color: #e5e5e5;
    font-size: 14px;
}}
button {{
    padding: 12px 18px;
    border-radius: 12px;
    border: 1px solid var(--border-soft);
    background: #1b1b1b;
    color: var(--text);
    font-size: 15px;
    cursor: pointer;
}}
button:hover:enabled {{
    filter: brightness(1.08);
}}
button:disabled {{
    opacity: 0.45;
    cursor: not-allowed;
}}
.scan-btn {{
    background: var(--green);
    border-color: var(--green);
    font-weight: 700;
    min-width: 180px;
}}
.status {{
    margin-top: 16px;
    color: #d1d5db;
    font-size: 14px;
}}
.terminal-title {{
    margin-top: 22px;
    margin-bottom: 10px;
    font-weight: 700;
}}
.terminal {{
    margin-top: 0;
    min-height: 420px;
    max-height: 560px;
    overflow-y: auto;
    padding: 16px;
    border-radius: 14px;
    border: 1px solid var(--border);
    background: #000;
    color: #e5e7eb;
    font-family: Consolas, "Courier New", monospace;
    white-space: pre-wrap;
}}
.log-line {{
    display: block;
    margin-bottom: 2px;
}}
.log-info {{ color: #e5e7eb; }}
.log-success {{ color: var(--green-soft); }}
.log-warning {{ color: var(--yellow); }}
.log-error {{ color: var(--red-soft); }}
@media (max-width: 760px) {{
    .grid {{
        grid-template-columns: 1fr;
    }}
}}
</style>
</head>
<body>
<div class="wrap">
    <div class="card">
        <h1 class="title">EICH - Scan &amp; Meet | Local Testing Console</h1>
        <p class="subtitle">Validation-driven scan flow with rerun, debug archiving, and report access.</p>

        <div class="grid">
            <div class="field">
                <label for="institutionName">Institute Name</label>
                <input id="institutionName" type="text" maxlength="120" placeholder="Enter institute name">
                <div id="institutionMessage" class="field-message"></div>
            </div>
            <div class="field">
                <label for="citySelect">City</label>
                <select id="citySelect">
                    <option value="">Select city</option>
                    {city_html}
                </select>
                <div id="cityMessage" class="field-message"></div>
            </div>
        </div>

        <div class="row">
            <label class="check" for="debugFlag">
                <input id="debugFlag" type="checkbox" checked>
                <span>Debug Mode</span>
            </label>
        </div>

        <div class="row">
            <button id="scanBtn" class="scan-btn" data-running="false" disabled>SCAN</button>
            <button id="rerunBtn" disabled>Rerun Last</button>
            <button id="clearBtn">Clear Screen</button>
            <button id="openBtn" disabled>Open Last Report</button>
        </div>

        <div class="status" id="statusText">Status: Waiting for institute verification</div>

        <div class="terminal-title">Updator Screen</div>
        <div id="terminal" class="terminal"></div>
    </div>
</div>

<script>
const CITY_OPTIONS = {city_json};
const instituteInput = document.getElementById("institutionName");
const citySelect = document.getElementById("citySelect");
const debugFlag = document.getElementById("debugFlag");
const scanBtn = document.getElementById("scanBtn");
const rerunBtn = document.getElementById("rerunBtn");
const clearBtn = document.getElementById("clearBtn");
const openBtn = document.getElementById("openBtn");
const terminal = document.getElementById("terminal");
const statusText = document.getElementById("statusText");
const institutionMessage = document.getElementById("institutionMessage");
const cityMessage = document.getElementById("cityMessage");

let currentJobId = null;
let pollTimer = null;
let renderedCount = 0;
let lastReportPath = null;
let lastPayload = null;
let validationRequestId = 0;
let validationState = {{ valid: false, warnings: [], errors: [], pending: false }};

function setMessage(element, kind, text) {{
    element.className = "field-message" + (kind ? " " + kind : "");
    element.textContent = text || "";
}}

function setInputState(field, kind) {{
    field.classList.remove("valid", "invalid");
    if (kind === "valid") {{
        field.classList.add("valid");
    }} else if (kind === "invalid") {{
        field.classList.add("invalid");
    }}
}}

function classifyLine(line) {{
    const upper = String(line || "").toUpperCase();
    if (upper.includes("[ERROR]")) return "log-error";
    if (upper.includes("[WARNING]")) return "log-warning";
    if (upper.includes("[SUCCESS]")) return "log-success";
    return "log-info";
}}

function appendLines(lines) {{
    for (const line of lines) {{
        const span = document.createElement("span");
        span.className = "log-line " + classifyLine(line);
        span.textContent = line;
        terminal.appendChild(span);
    }}
    terminal.scrollTop = terminal.scrollHeight;
}}

function clearTerminal() {{
    terminal.innerHTML = "";
    renderedCount = 0;
}}

function setReportPath(path) {{
    lastReportPath = path || null;
    openBtn.disabled = !lastReportPath;
}}

function updateButtons() {{
    const running = scanBtn.dataset.running === "true";
    scanBtn.disabled = running || validationState.pending || !validationState.valid;
    rerunBtn.disabled = running || !lastPayload;
}}

function setRunning(running) {{
    scanBtn.dataset.running = running ? "true" : "false";
    scanBtn.textContent = running ? "Running..." : "SCAN";
    if (running) {{
        statusText.textContent = "Status: Running";
    }}
    updateButtons();
}}

async function validateForm(showMessages = true) {{
    const institutionName = instituteInput.value.trim().replace(/\\s+/g, " ");
    const city = citySelect.value;
    const requestId = ++validationRequestId;

    validationState = {{ valid: false, warnings: [], errors: [], pending: true }};
    updateButtons();

    if (showMessages) {{
        setMessage(institutionMessage, "info", institutionName ? "Verifying..." : "Enter an institute name.");
        setMessage(cityMessage, "info", city ? "Checking city..." : "Select a city.");
    }}

    statusText.textContent = "Status: Verifying...";

    try {{
        const response = await fetch("/validate_institute", {{
            method: "POST",
            headers: {{ "Content-Type": "application/json" }},
            body: JSON.stringify({{ institute_name: institutionName, city }})
        }});
        const data = await response.json();

        if (requestId !== validationRequestId) {{
            return false;
        }}

        validationState = {{
            valid: Boolean(data.valid),
            warnings: data.warnings || [],
            errors: data.errors || [],
            pending: false
        }};

        if (data.valid) {{
            setInputState(instituteInput, "valid");
            setInputState(citySelect, "valid");
            setMessage(institutionMessage, data.warnings && data.warnings.length ? "warning" : "success", data.message || "Ready to scan");
            setMessage(cityMessage, data.warnings && data.warnings.length ? "warning" : "success", data.warnings && data.warnings.length ? data.warnings.join(" ") : "Ready to scan");
            statusText.textContent = data.warnings && data.warnings.length ? "Status: Ready to scan with warning" : "Status: Ready to scan";
        }} else {{
            setInputState(instituteInput, "invalid");
            setInputState(citySelect, city ? "valid" : "invalid");
            setMessage(institutionMessage, "error", data.message || "Invalid input");
            setMessage(cityMessage, "error", (data.errors || []).join(" "));
            statusText.textContent = "Status: Validation blocked scan";
        }}
    }} catch (error) {{
        if (requestId !== validationRequestId) {{
            return false;
        }}

        validationState = {{
            valid: false,
            warnings: [],
            errors: ["Validation failed safely."],
            pending: false
        }};
        setInputState(instituteInput, "invalid");
        setInputState(citySelect, "invalid");
        setMessage(institutionMessage, "error", "Validation failed safely.");
        setMessage(cityMessage, "error", "Please retry.");
        statusText.textContent = "Status: Validation failed safely";
    }}

    updateButtons();
    return validationState.valid;
}}

async function pollJob() {{
    if (!currentJobId) {{
        return;
    }}

    const response = await fetch("/stream/" + encodeURIComponent(currentJobId));
    const data = await response.json();

    const freshLines = (data.lines || []).slice(renderedCount);
    appendLines(freshLines);
    renderedCount = (data.lines || []).length;

    if (data.done) {{
        clearInterval(pollTimer);
        pollTimer = null;
        setRunning(false);
        setReportPath(data.report_path);
        statusText.textContent = data.report_path ? "Status: Complete" : "Status: Complete (report not detected)";
    }}
}}

async function startRun(payload) {{
    const ready = await validateForm(true);
    if (!ready) {{
        return;
    }}

    lastPayload = payload;
    setReportPath(null);
    rerunBtn.disabled = false;
    clearTerminal();
    setRunning(true);

    const response = await fetch("/run", {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(payload)
    }});
    const data = await response.json();

    if (!response.ok) {{
        setRunning(false);
        appendLines(["[ERROR] " + (data.error || "Scan start failed")]);
        statusText.textContent = "Status: Failed to start scan";
        return;
    }}

    currentJobId = data.job_id;
    appendLines(["[INFO] Job queued: " + currentJobId]);

    if (pollTimer) {{
        clearInterval(pollTimer);
    }}

    pollTimer = setInterval(() => {{
        pollJob().catch(error => {{
            clearInterval(pollTimer);
            pollTimer = null;
            setRunning(false);
            appendLines(["[ERROR] Polling failed: " + error.message]);
            statusText.textContent = "Status: Polling failed";
        }});
    }}, 1000);
}}

function buildPayload() {{
    return {{
        institution_name: instituteInput.value.trim().replace(/\\s+/g, " "),
        city: citySelect.value,
        debug: debugFlag.checked
    }};
}}

instituteInput.addEventListener("input", () => {{
    validationState = {{ valid: false, warnings: [], errors: [], pending: false }};
    setInputState(instituteInput, "");
    setMessage(institutionMessage, "info", "Verifying...");
    statusText.textContent = "Status: Waiting for institute verification";
    updateButtons();
}});

citySelect.addEventListener("change", () => {{
    validateForm(true);
}});

instituteInput.addEventListener("blur", () => {{
    validateForm(true);
}});

scanBtn.addEventListener("click", () => {{
    startRun(buildPayload());
}});

rerunBtn.addEventListener("click", () => {{
    if (lastPayload) {{
        startRun({{ ...lastPayload }});
    }}
}});

clearBtn.addEventListener("click", () => {{
    clearTerminal();
}});

openBtn.addEventListener("click", () => {{
    if (lastReportPath) {{
        window.open("/open_report?path=" + encodeURIComponent(lastReportPath), "_blank");
    }}
}});

updateButtons();
</script>
</body>
</html>"""


@app.get("/")
def index():
    return page_html()


@app.post("/validate_institute")
def validate_institute():
    payload = request.get_json(silent=True) or {}
    institution_name = payload.get("institute_name")
    city = payload.get("city")
    return jsonify(validate_inputs(institution_name, city))


@app.post("/run")
def run_job():
    payload = request.get_json(silent=True) or {}
    institution_name = payload.get("institution_name")
    city = payload.get("city")
    debug = bool(payload.get("debug", False))

    validation = validate_inputs(institution_name, city)
    if not validation["valid"]:
        return jsonify({"error": validation["message"], "validation": validation}), 400

    normalized_payload = {
        "institution_name": clean_text(institution_name),
        "city": clean_text(city),
        "debug": debug,
    }

    with LAST_PAYLOAD_LOCK:
        global LAST_PAYLOAD
        LAST_PAYLOAD = dict(normalized_payload)

    job_id = str(uuid.uuid4())

    with JOBS_LOCK:
        JOBS[job_id] = {
            "lines": [],
            "done": False,
            "report_path": None,
        }

    threading.Thread(
        target=run_pipeline_job,
        args=(
            job_id,
            normalized_payload["institution_name"],
            normalized_payload["city"],
            normalized_payload["debug"],
        ),
        daemon=True,
    ).start()

    return jsonify({"job_id": job_id})


@app.get("/stream/<job_id>")
def stream_job(job_id):
    with JOBS_LOCK:
        job = JOBS.get(job_id)

        if job is None:
            return jsonify({"lines": [], "done": True, "report_path": None})

        if job["done"] and not job["report_path"]:
            fallback = get_latest_report_simple()
            if fallback:
                job["report_path"] = fallback

        print("[DEBUG] report_path sent to UI:", job["report_path"])
        return jsonify(
            {
                "lines": list(job["lines"]),
                "done": bool(job["done"]),
                "report_path": job["report_path"],
            }
        )


@app.get("/open_report")
def open_report():
    raw_path = request.args.get("path")
    if not raw_path:
        return "Missing path", 400

    report_path = Path(raw_path)
    if not report_path.is_absolute():
        report_path = (PROJECT_ROOT / report_path).resolve()

    if not report_path.exists():
        return "Report not found", 404

    return send_file(report_path)

if __name__ == "__main__":
    PORT = int(os.environ.get("EICH_PORT", 8000))
    print(f"Server running at http://127.0.0.1:{PORT}")
    app.run(port=PORT, debug=False, threaded=True)
