import json
import re
import pandas as pd

DEPARTMENTS = ["Housekeeping", "Front Desk", "Food", "Maintenance", "Billing"]
SEVERITIES = ["Low", "Medium", "High"]
REQUIRED_COLUMNS = ["review_id", "hotel_branch", "stay_month", "rating", "review_text"]

def redact_guest_names(text: str) -> str:
    text = str(text)
    text = re.sub(
        r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?",
        "[GUEST]", text
    )
    text = re.sub(
        r"\b(?:my name is|guest name is|I am)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?",
        "[GUEST]", text, flags=re.IGNORECASE
    )
    return text

def parse_json_response(content: str):
    content = (content or "").strip()
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content, flags=re.IGNORECASE)
    try:
        return json.loads(content)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}|\[.*\]", content, flags=re.DOTALL)
        if not match:
            raise ValueError("The AI response was not valid JSON.")
        try:
            return json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise ValueError("The AI response contained malformed JSON.") from exc

def validate_complaints(payload, original_review: str):
    if isinstance(payload, dict):
        payload = payload.get("complaints", [])
    if not isinstance(payload, list):
        raise ValueError("Expected a JSON list of complaints.")
    valid = []
    original = str(original_review).casefold()
    for item in payload:
        if not isinstance(item, dict):
            continue
        issue = str(item.get("issue", "")).strip()
        department = str(item.get("department", "")).strip()
        severity = str(item.get("severity", "")).strip().title()
        evidence = str(item.get("evidence", item.get("supporting_phrase", ""))).strip()
        if not issue or department not in DEPARTMENTS or severity not in SEVERITIES or not evidence:
            continue
        if evidence.casefold() not in original:
            continue
        valid.append({"issue": issue, "department": department, "severity": severity, "evidence": evidence})
    return valid

def validate_dataset(df: pd.DataFrame):
    missing = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        return False, "Missing required columns: " + ", ".join(missing)
    if df.empty:
        return False, "The uploaded CSV is empty."
    df = df.copy()
    df["rating"] = pd.to_numeric(df["rating"], errors="coerce")
    if df["rating"].isna().any() or not df["rating"].between(1, 5).all():
        return False, "Rating must contain numeric values from 1 to 5."
    if df["review_text"].isna().any():
        return False, "Review text cannot be empty."
    return True, ""
