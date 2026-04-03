import json
import re

input_file = "data/sample_psg.json"
output_file = "data/sample_psg_fixed.json"

with open(input_file, "r", encoding="utf-8") as f:
    raw = f.read()

# -----------------------------
# STEP 1 — Remove markdown / noise
# -----------------------------
raw = raw.strip()
raw = raw.replace("```json", "").replace("```", "")

# -----------------------------
# STEP 2 — Fix double quotes inside text
# -----------------------------
# Replace patterns like: Sons"" → Sons"
raw = re.sub(r'""+', '"', raw)

# -----------------------------
# STEP 3 — Fix unescaped quotes inside strings
# (critical for names like PSG & Sons Charities)
# -----------------------------
raw = re.sub(r'([A-Za-z])"([A-Za-z])', r'\1 \2', raw)

# -----------------------------
# STEP 4 — Ensure valid JSON keys
# -----------------------------
# Replace single quotes with double quotes ONLY if needed
raw = raw.replace("'", '"')

# -----------------------------
# STEP 5 — Remove Python None/True/False
# -----------------------------
raw = raw.replace("None", "null")
raw = raw.replace("True", "true")
raw = raw.replace("False", "false")

# -----------------------------
# STEP 6 — FINAL PARSE
# -----------------------------
try:
    data = json.loads(raw)
except json.JSONDecodeError as e:
    print("\n❌ JSON still invalid")
    print("Error:", e)

    # Save debug file
    with open("data/debug_failed.json", "w", encoding="utf-8") as f:
        f.write(raw)

    print("\nSaved debug file: data/debug_failed.json")
    raise

# -----------------------------
# STEP 7 — SAVE CLEAN JSON
# -----------------------------
with open(output_file, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)

print("\n✅ Fixed JSON created:", output_file)