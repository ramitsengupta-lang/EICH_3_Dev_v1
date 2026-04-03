from src.utils.data_merge import safe_merge

def run_tests():
    print("\n==============================")
    print("TEST: SAFE MERGE")
    print("==============================\n")

    # -----------------------------
    # CASE 1 — None should NOT overwrite
    # -----------------------------
    result = safe_merge("valid", None)
    print("CASE 1 (None):", result)

    # -----------------------------
    # CASE 2 — Empty string should NOT overwrite
    # -----------------------------
    result = safe_merge("valid", "")
    print("CASE 2 (Empty string):", result)

    # -----------------------------
    # CASE 3 — Empty list should NOT overwrite
    # -----------------------------
    result = safe_merge([1, 2], [])
    print("CASE 3 (Empty list):", result)

    # -----------------------------
    # CASE 4 — Valid new value should overwrite
    # -----------------------------
    result = safe_merge("old", "new")
    print("CASE 4 (Valid overwrite):", result)

    # -----------------------------
    # CASE 5 — Numeric 0 should be accepted (CRITICAL)
    # -----------------------------
    result = safe_merge(100, 0)
    print("CASE 5 (Zero value):", result)

    # -----------------------------
    # CASE 6 — List overwrite
    # -----------------------------
    result = safe_merge([1], [2, 3])
    print("CASE 6 (List overwrite):", result)

    print("\n==============================\n")

if __name__ == "__main__":
    run_tests()
