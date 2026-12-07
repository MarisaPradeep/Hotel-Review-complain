import json
import os
import re
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="Hotel Review Complaint Extractor", page_icon="🏨", layout="wide")

DEPARTMENTS = ["Housekeeping", "Front Desk", "Food", "Maintenance", "Billing"]
SEVERITIES = ["Low", "Medium", "High"]
REQUIRED_COLUMNS = ["review_id", "hotel_branch", "stay_month", "rating", "review_text"]
DEFAULT_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

st.title("🏨 Hotel Review Complaint Extractor")
st.caption("Turn guest feedback into evidence-backed, department-wise action items.")

def redact_guest_names(text: str) -> str:
    """Remove common honorific + name patterns and simple two-word capitalized names."""
    text = str(text)
    text = re.sub(
        r"\b(?:Mr|Mrs|Ms|Miss|Dr|Prof)\.?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?",
        "[GUEST]",
        text,
    )
    # Redact names following common identifying phrases.
    text = re.sub(
        r"\b(?:my name is|guest name is|I am)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?",
        "[GUEST]",
        text,
        flags=re.IGNORECASE,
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
    """Keep only well-formed complaints with evidence found in the original review."""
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
        valid.append({
            "issue": issue,
            "department": department,
            "severity": severity,
            "evidence": evidence,
        })
    return valid

def get_client():
    api_key = st.secrets.get("GROQ_API_KEY", None) if hasattr(st, "secrets") else None
    api_key = api_key or os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("Groq API key not found. Add GROQ_API_KEY to .env or Streamlit Secrets.")
    return Groq(api_key=api_key)

def extract_from_review(client, review_text: str, model: str):
    safe_text = redact_guest_names(review_text)
    system_prompt = """You extract explicit complaints from hotel reviews.
Return ONLY valid JSON in this exact shape:
{"complaints":[{"issue":"short issue","department":"Housekeeping|Front Desk|Food|Maintenance|Billing","severity":"Low|Medium|High","evidence":"exact supporting phrase from the supplied review"}]}
Rules:
- Use only the five listed departments and exact spelling.
- Each complaint must cite an exact phrase copied from the supplied review.
- Do not invent problems. If there is no complaint, return {"complaints":[]}.
- A positive comment is not a complaint.
- Severity: Low = minor inconvenience; Medium = clear service/product problem; High = serious disruption or safety concern.
- One distinct issue per complaint. Do not duplicate the same issue."""
    user_prompt = "Extract complaints from this review. The evidence phrase must occur verbatim in the text below:\n\n" + safe_text
    completion = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
    )
    payload = parse_json_response(completion.choices[0].message.content)
    # Evidence must also exist in the original text. Name redaction can invalidate a phrase,
    # which is intentional: unsupported evidence is rejected.
    return validate_complaints(payload, review_text)

def draft_management_response(client, review_text: str, model: str):
    safe_text = redact_guest_names(review_text)
    completion = client.chat.completions.create(
        model=model,
        temperature=0.3,
        messages=[
            {"role": "system", "content": (
                "Write a concise, polite hotel management response to the guest review. "
                "Acknowledge the specific feedback and state a practical follow-up. "
                "Do not admit legal liability, promise or offer compensation, or invent facts. "
                "Do not include guest names."
            )},
            {"role": "user", "content": "Review:\n" + safe_text},
        ],
    )
    return completion.choices[0].message.content.strip()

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

with st.sidebar:
    st.header("Settings")
    model_name = st.text_input("Groq model", value=DEFAULT_MODEL)
    st.caption("API key is read from .env locally or Streamlit Secrets when deployed.")
    st.divider()
    st.write("Allowed departments")
    for department in DEPARTMENTS:
        st.write("• " + department)

uploaded = st.file_uploader("Upload hotel_reviews.csv", type=["csv"])
if uploaded is None:
    sample_path = Path(__file__).parent / "data" / "hotel_reviews.csv"
    if sample_path.exists():
        st.info("No file uploaded. You can use the included sample dataset below.")
        if st.button("Load sample dataset"):
            st.session_state["hotel_df"] = pd.read_csv(sample_path)
    if "hotel_df" not in st.session_state:
        st.write("CSV columns required: `review_id`, `hotel_branch`, `stay_month`, `rating`, `review_text`.")
        st.stop()
    df = st.session_state["hotel_df"].copy()
else:
    try:
        df = pd.read_csv(uploaded)
    except Exception as exc:
        st.error(f"Could not read CSV: {exc}")
        st.stop()

ok, error = validate_dataset(df)
if not ok:
    st.error(error)
    st.stop()

df["rating"] = pd.to_numeric(df["rating"])
st.subheader("1. Dataset preview")
st.dataframe(df.head(20), use_container_width=True)
c1, c2, c3 = st.columns(3)
c1.metric("Total reviews", f"{len(df):,}")
c2.metric("Average rating", f"{df['rating'].mean():.2f} / 5")
c3.metric("Hotel branches", df["hotel_branch"].nunique())

st.subheader("2. Rating analysis")
avg_branch = df.groupby("hotel_branch", as_index=False)["rating"].mean().sort_values("rating", ascending=False)
avg_month = df.groupby("stay_month", as_index=False)["rating"].mean()
left, right = st.columns(2)
with left:
    st.markdown("**Average rating by branch**")
    st.dataframe(avg_branch.round(2), use_container_width=True)
    st.bar_chart(avg_branch.set_index("hotel_branch"))
with right:
    st.markdown("**Average rating by month**")
    st.dataframe(avg_month.round(2), use_container_width=True)

st.subheader("3. AI complaint extraction")
st.write("Each review is sent individually with only its review text. Guest-name patterns are redacted before the API call.")
if "complaint_rows" not in st.session_state:
    st.session_state["complaint_rows"] = None

if st.button("Extract complaints from all reviews", type="primary"):
    try:
        client = get_client()
    except Exception as exc:
        st.error(str(exc))
        st.stop()
    results = []
    progress = st.progress(0)
    status = st.empty()
    for idx, row in df.iterrows():
        status.write(f"Processing review {idx + 1} of {len(df)} — {row['review_id']}")
        try:
            complaints = extract_from_review(client, str(row["review_text"]), model_name)
            if complaints:
                for complaint in complaints:
                    results.append({
                        "review_id": row["review_id"],
                        "hotel_branch": row["hotel_branch"],
                        "stay_month": row["stay_month"],
                        **complaint,
                    })
        except Exception as exc:
            results.append({
                "review_id": row["review_id"],
                "hotel_branch": row["hotel_branch"],
                "stay_month": row["stay_month"],
                "issue": "Extraction error: " + str(exc),
                "department": "Unclassified",
                "severity": "Unknown",
                "evidence": "",
            })
        progress.progress((idx + 1) / len(df))
    st.session_state["complaint_rows"] = pd.DataFrame(results)
    status.success("Extraction finished.")

complaints_df = st.session_state.get("complaint_rows")
if complaints_df is not None:
    if complaints_df.empty:
        st.success("No complaints were detected in the processed reviews.")
    else:
        clean = complaints_df[complaints_df["department"].isin(DEPARTMENTS)].copy()
        st.markdown("**Department-wise complaint counts**")
        counts = clean.groupby("department").size().reindex(DEPARTMENTS, fill_value=0).rename("complaint_count")
        st.dataframe(counts.reset_index().rename(columns={"index": "department"}), use_container_width=True)
        st.markdown("**Complaint details**")
        dept_filter = st.multiselect("Filter departments", DEPARTMENTS, default=DEPARTMENTS)
        severity_filter = st.multiselect("Filter severity", SEVERITIES, default=SEVERITIES)
        filtered = clean[clean["department"].isin(dept_filter) & clean["severity"].isin(severity_filter)]
        st.dataframe(filtered, use_container_width=True)
        st.download_button(
            "Download complaints as CSV",
            data=filtered.to_csv(index=False).encode("utf-8"),
            file_name="hotel_complaints.csv",
            mime="text/csv",
        )
        if "severity" in clean.columns:
            st.markdown("**Severity breakdown**")
            severity_counts = clean.groupby(["department", "severity"]).size().unstack(fill_value=0)
            st.dataframe(severity_counts, use_container_width=True)

st.subheader("4. Draft a management response")
review_options = df["review_id"].astype(str).tolist()
selected_id = st.selectbox("Select a review", review_options)
selected_row = df[df["review_id"].astype(str) == selected_id].iloc[0]
st.write("Selected review:")
st.info(str(selected_row["review_text"]))
if st.button("Generate management response"):
    try:
        client = get_client()
        response = draft_management_response(client, str(selected_row["review_text"]), model_name)
        st.session_state["management_response"] = response
    except Exception as exc:
        st.error(f"Could not generate response: {exc}")
if st.session_state.get("management_response"):
    st.text_area("Suggested response (review before sending)", st.session_state["management_response"], height=150)

st.caption("AI output is a draft for human review. Evidence validation rejects complaints whose quoted phrase is not present in the original review.")
