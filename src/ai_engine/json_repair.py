"""
EICH SYSTEM
STEP 7 — JSON Repair (ENHANCED)

Purpose
-------
Repair malformed AI responses with intelligent recovery:
- Detect truncation patterns
- Preserve partial data (don't delete)
- Smart closing of incomplete structures
- Better error diagnostics

AI responses often contain:
- incomplete strings (truncated mid-word)
- unclosed brackets/braces
- trailing commas
- explanatory text mixed with JSON
"""

import json
import re

PROTECTED_FIELDS = {
    "placement_rate_overall",
    "median_salary_overall",
    "naac_grade",
    "sanctioned_intake_total",
}


def is_missing_value(value) -> bool:
    if value in [None, "", "null"]:
        return True

    if isinstance(value, (list, dict)):
        return len(value) == 0

    return False


def has_valid_numeric_value(value) -> bool:
    return isinstance(value, (int, float)) and value > 0


def can_fill_from_enrichment(field_name, current_value) -> bool:
    if has_valid_numeric_value(current_value):
        return False

    if current_value is None or current_value == "":
        return True

    if isinstance(current_value, list) and len(current_value) == 0:
        return True

    return False


def merge_missing_data(base, incoming, field_name=None):
    if has_valid_numeric_value(base):
        return base

    if isinstance(base, dict) and isinstance(incoming, dict):
        merged = dict(base)

        for key, value in incoming.items():
            if key in merged:
                merged[key] = merge_missing_data(merged[key], value, key)
            else:
                merged[key] = value

        return merged

    if isinstance(base, list) and isinstance(incoming, list):
        if not base:
            return incoming

        if not incoming:
            return base

        if (
            all(isinstance(item, dict) for item in base) and
            all(isinstance(item, dict) for item in incoming)
        ):
            merged = list(base)

            for index, item in enumerate(incoming):
                if index < len(merged):
                    merged[index] = merge_missing_data(
                        merged[index],
                        item,
                        field_name,
                    )
                else:
                    merged.append(item)

            return merged

        merged = list(base)
        for item in incoming:
            if item not in merged:
                merged.append(item)
        return merged

    if can_fill_from_enrichment(field_name, base):
        return incoming

    return base


# ----------------------------------------
# TRUNCATION DETECTION
# ----------------------------------------

def detect_truncation_patterns(text: str) -> dict:
    """
    Detect common truncation patterns.
    Returns dict with detected issues.
    """
    issues = {
        "unclosed_string": False,
        "unclosed_array": False,
        "unclosed_object": False,
        "trailing_comma": False,
        "incomplete_word": False,
    }
    
    # Check for unclosed string at end
    if text.rstrip().endswith('"') is False:
        # Count quotes - if odd, likely unclosed
        quote_count = text.count('"') - text.count('\\"')
        if quote_count % 2 == 1:
            issues["unclosed_string"] = True
    
    # Check bracket balance
    open_braces = text.count("{") - text.count("}")
    open_brackets = text.count("[") - text.count("]")
    
    if open_braces > 0:
        issues["unclosed_object"] = True
    if open_brackets > 0:
        issues["unclosed_array"] = True
    
    # Check trailing commas
    if re.search(r',\s*[}\]]', text):
        issues["trailing_comma"] = True
    
    return issues


def has_truncation(text: str) -> bool:
    """Check if text shows signs of truncation."""
    issues = detect_truncation_patterns(text)
    return any(issues.values())


# ----------------------------------------
# INTELLIGENT TRUNCATION RECOVERY
# ----------------------------------------

def recover_incomplete_string(text: str) -> str:
    """
    Detect unclosed string and close it properly.
    If truncated mid-content, tries to close before the structural mess.
    """
    # If last char is quote and unclosed, just return
    if text.rstrip().endswith('"'):
        return text
    
    # Count quotes to verify odd number
    quote_count = text.count('"') - text.count('\\"')
    if quote_count % 2 == 0:
        return text  # Already balanced
    
    # Find last quote position
    last_quote_pos = text.rfind('"')
    if last_quote_pos == -1:
        return text
    
    # Check what comes after last quote
    after_quote = text[last_quote_pos + 1:].strip()
    
    # If there's structural content after quote, close it before the mess
    if after_quote and after_quote[0] in ['}', ']', ',', '"']:
        # Close the string at the last quote boundary
        text = text[:last_quote_pos + 1]
        # Append structural content
        text += after_quote
    elif after_quote:
        # Truncated mid-value (like "Byju')
        # Close the string and add any following structural content
        text = text[:last_quote_pos + 1]
        # Find where the actual structural content starts
        for i, ch in enumerate(after_quote):
            if ch in ['}', ']', ',']:
                text += after_quote[i:]
                break
    
    return text


def truncate_at_last_complete_structure(text: str) -> str:
    """
    If JSON is severely truncated, try to extract the last complete
    object/array before the truncation point.
    Works backward from the end to find the last complete structure.
    """
    # Count how many braces/brackets are open
    open_braces = text.count('{') - text.count('}')
    open_brackets = text.count('[') - text.count(']')
    
    if open_braces <= 0 and open_brackets <= 0:
        return text  # Seems complete (or dangling)
    
    # Try to find a position where we can safely close
    # by working backward through the text
    best_pos = len(text)
    
    # Remove trailing content until we might have valid JSON
    # Start from end and work backward
    for i in range(len(text) - 1, -1, -1):
        ch = text[i]
        
        # If we find a complete value boundary (comma, closing brace/bracket)
        # and the structure count is manageable, consider stopping here
        if ch in ['}', ']', ',']:
            test_str = text[:i + 1]
            test_braces = test_str.count('{') - test_str.count('}')
            test_brackets = test_str.count('[') - test_str.count(']')
            
            # If we're closer to balanced, return this point
            if abs(test_braces) < abs(open_braces) or abs(test_brackets) < abs(open_brackets):
                best_pos = i + 1
                break
    
    return text[:best_pos]


def recover_incomplete_array(text: str) -> str:
    """
    Intelligently close incomplete arrays.
    Preserves partial elements.
    """
    # Count open/close brackets
    open_count = text.count('[')
    close_count = text.count(']')
    
    if open_count <= close_count:
        return text
    
    missing = open_count - close_count
    
    # Close from inside out
    text = text.rstrip()
    
    # Remove any trailing comma before closing
    if text.endswith(','):
        text = text[:-1]
    
    # Add missing closing brackets
    text += ']' * missing
    
    return text


def recover_incomplete_object(text: str) -> str:
    """
    Intelligently close incomplete objects.
    Preserves partial data.
    """
    # Count open/close braces
    open_count = text.count('{')
    close_count = text.count('}')
    
    if open_count <= close_count:
        return text
    
    missing = open_count - close_count
    
    # Close from inside out
    text = text.rstrip()
    
    # Remove any trailing comma before closing
    if text.endswith(','):
        text = text[:-1]
    
    # Add missing closing braces
    text += '}' * missing
    
    return text


# ----------------------------------------
# CLEAN RAW AI OUTPUT
# ----------------------------------------

def clean_ai_response(text: str) -> str:
    """
    Remove markdown code fences and unnecessary text.
    """
    text = re.sub(r"```json", "", text, flags=re.IGNORECASE)
    text = re.sub(r"```", "", text)
    return text.strip()


# ----------------------------------------
# EXTRACT JSON BLOCK (ROBUST)
# ----------------------------------------

def extract_json_block(text: str) -> str:
    """
    Extract first JSON object using balanced braces.
    Handles truncated JSON by intelligent recovery.
    """
    start = text.find("{")
    
    if start == -1:
        raise ValueError("No JSON object found in AI response.")
    
    brace_count = 0
    end = None
    
    for i in range(start, len(text)):
        if text[i] == "{":
            brace_count += 1
        elif text[i] == "}":
            brace_count -= 1
            
            if brace_count == 0:
                end = i
                break
    
    # If properly closed
    if end is not None:
        return text[start:end + 1]
    
    # If truncated, extract remaining and recover
    return text[start:]


# ----------------------------------------
# SMART JSON REPAIR
# ----------------------------------------

def repair_json(text: str, debug=False) -> str:
    """
    Perform intelligent repairs:
    - Recover incomplete strings
    - Close incomplete brackets
    - Close incomplete braces
    - Remove trailing commas
    - Preserve partial data
    - Fallback: truncate at last complete structure
    """
    
    if debug:
        issues = detect_truncation_patterns(text)
        if any(issues.values()):
            print(f"[REPAIR DEBUG] Detected issues: {issues}")
    
    # Step 1: If severely truncated, try to find last complete structure
    if not text.rstrip().endswith('}') and not text.rstrip().endswith(']'):
        test_text = truncate_at_last_complete_structure(text)
        if test_text != text and debug:
            print(f"[REPAIR DEBUG] Truncated at last complete structure")
        text = test_text
    
    # Step 2: Recover incomplete string
    text = recover_incomplete_string(text)
    
    # Step 3: Remove trailing commas (before closing)
    text = re.sub(r',\s*}', '}', text)
    text = re.sub(r',\s*]', ']', text)
    
    # Step 4: Recover incomplete arrays and objects
    text = recover_incomplete_array(text)
    text = recover_incomplete_object(text)
    
    # Step 5: Additional cleanup
    # Remove control characters except whitespace/common punctuation
    text = ''.join(ch for ch in text if ord(ch) >= 32 or ch in '\n\r\t')
    
    return text


# ----------------------------------------
# PARSE JSON SAFELY
# ----------------------------------------

def parse_json(text: str) -> dict:
    """
    Convert repaired JSON text to Python dictionary.
    Raises ValueError with diagnostic info on failure.
    """
    if isinstance(text, str):
        text = text.strip()
        if text.startswith("```"):
            text = text.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        # Provide diagnostic info
        lines = text.split('\n')
        error_line = lines[min(e.lineno - 1, len(lines) - 1)] if e.lineno else ""
        
        raise ValueError(
            f"JSON parse failed at line {e.lineno}: {e.msg}\n"
            f"Line content: {error_line}\n"
            f"Position: {e.colno}"
        )


def normalize_sanctioned_intake_total(parsed: dict) -> dict:
    institution_profile = parsed.get("institution_profile")
    if not isinstance(institution_profile, dict):
        return parsed

    sanctioned_intake_total = institution_profile.get("sanctioned_intake_total")

    # -----------------------------
    # HANDLE MISSING VALUES
    # -----------------------------
    if sanctioned_intake_total in [None, "", "NA", "null"]:
        sanctioned_intake_total = None

    # -----------------------------
    # HANDLE STRING NUMERIC
    # -----------------------------
    elif isinstance(sanctioned_intake_total, str):
        try:
            sanctioned_intake_total = int(float(sanctioned_intake_total))
        except:
            sanctioned_intake_total = None

    # -----------------------------
    # HANDLE FLOAT (EDGE CASE)
    # -----------------------------
    elif isinstance(sanctioned_intake_total, float):
        sanctioned_intake_total = int(sanctioned_intake_total)

    # -----------------------------
    # HANDLE INVALID TYPES
    # -----------------------------
    elif not isinstance(sanctioned_intake_total, int):
        sanctioned_intake_total = None

    institution_profile["sanctioned_intake_total"] = sanctioned_intake_total
    return parsed

# ----------------------------------------
# MAIN PIPELINE
# ----------------------------------------

def repair_and_parse(ai_response, debug=False) -> dict:
    """
    Handles multi-stage AI output:
    {
      "core": "...",
      "performance": "...",
      ...
    }
    
    Intelligently recovers from truncation.
    """
    
    final_data = {}
    
    try:
        # Case 1: If input is dict (your actual pipeline)
        if isinstance(ai_response, dict):
            for key, value in ai_response.items():
                # --- INTELLIGENCE TYPE CHECK PATCH ---
                if key == "intelligence":
                    if isinstance(value, dict):
                        final_data["intelligence"] = value
                        continue
                    else:
                        value = repair_and_parse(value)
                        final_data["intelligence"] = value
                        continue
                try:
                    cleaned = clean_ai_response(value)
                    # Skip empty
                    if not cleaned.strip():
                        if debug:
                            print(f"[REPAIR] {key}: Empty response, skipping")
                        continue
                    # Detect truncation
                    is_truncated = has_truncation(cleaned)
                    if debug and is_truncated:
                        print(f"[REPAIR] {key}: Detected truncation, recovering...")
                    json_block = extract_json_block(cleaned)
                    repaired = repair_json(json_block, debug=debug)
                    parsed = parse_json(repaired)
                    parsed = normalize_sanctioned_intake_total(parsed)
                    final_data = merge_missing_data(final_data, parsed)
                    if debug:
                        print(f"[REPAIR] OK {key}: Successfully repaired and parsed")
                except Exception as e:
                    print(f"[JSON ERROR] {key}: {str(e)}")
                    if debug:
                        print(f"[REPAIR DEBUG] Raw text (first 200 chars): {value[:200]}")
            return final_data
        
        # Case 2: If input is string (fallback)
        else:
            cleaned = clean_ai_response(ai_response)
            json_block = extract_json_block(cleaned)
            repaired = repair_json(json_block, debug=debug)
            parsed = parse_json(repaired)
            parsed = normalize_sanctioned_intake_total(parsed)
            return parsed
    
    except Exception as e:
        print("\n[ERROR] JSON repair failed")
        print(f"Error: {str(e)}")
        
        return {}



# ----------------------------------------
# TEST
# ----------------------------------------

if __name__ == "__main__":

    sample_ai_output = """
    Here is the data you requested:

    ```json
    {
        "institution_profile": {
            "institution_name": "St Joseph's College",
            "city": "Chennai"
        },
    }
    ```
    """

    result = repair_and_parse(sample_ai_output)

    print(result)
