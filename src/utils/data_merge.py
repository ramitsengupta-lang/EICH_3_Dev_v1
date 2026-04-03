def safe_merge(existing, new):
    """
    Return existing if new is None, empty string, or empty list. Otherwise, return new.
    """
    if new is None:
        return existing
    if new == "":
        return existing
    if new == []:
        return existing
    return new
