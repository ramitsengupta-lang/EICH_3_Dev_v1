import requests

BLACKLIST = [
    "wikipedia",
    "collegedunia",
    "shiksha",
    "careers360",
    "linkedin",
    "facebook",
    "instagram"
]

def validate_website(website: str, institution_name: str, debug=False):

    if not website:
        return None, 0.3

    url = website.lower()

    # -------------------------
    # 1. Blacklist check
    # -------------------------
    if any(bad in url for bad in BLACKLIST):
        if debug:
            print("[VALIDATOR] Rejected (blacklist):", website)
        return None, 0.3

    # -------------------------
    # 2. Domain check
    # -------------------------
    if not any(x in url for x in [".edu", ".ac.in", "college", "university"]):
        if debug:
            print("[VALIDATOR] Weak domain:", website)
        confidence = 0.6
    else:
        confidence = 0.9

    # -------------------------
    # 3. Content validation
    # -------------------------
    try:
        resp = requests.get(website, timeout=8, headers={"User-Agent": "Mozilla/5.0"})
        text = resp.text.lower()

        name_parts = institution_name.lower().split()

        matches = sum(1 for part in name_parts if part in text)

        if matches < max(1, len(name_parts) // 2):
            if debug:
                print("[VALIDATOR] Content mismatch:", website)
            return None, 0.3

    except Exception as e:
        if debug:
            print("[VALIDATOR] Request failed:", e)
        return None, 0.3

    if debug:
        print("[VALIDATOR] Accepted:", website, "Confidence:", confidence)

    return website, confidence
