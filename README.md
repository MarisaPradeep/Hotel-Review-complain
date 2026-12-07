# Hotel Review Complaint Extractor (AI-22)

A Streamlit mini-project that reads hotel reviews from CSV, calculates rating summaries with pandas, extracts evidence-backed complaints using the Groq API, routes complaints to the correct department, and drafts a management response.

## Features
- CSV upload and preview with required-column and rating validation.
- Average rating by hotel branch and stay month (pandas).
- AI complaint extraction into JSON fields: `issue`, `department`, `severity`, `evidence`.
- Fixed departments: Housekeeping, Front Desk, Food, Maintenance, Billing.
- Exact evidence validation: a complaint is retained only when its supporting phrase occurs in the original review.
- Department counts, severity breakdown, filters, and CSV export.
- Management response draft that avoids legal-liability admissions and compensation offers.
- Guest-name pattern redaction before API calls.
- API, invalid-output, and empty-result error handling.

## Dataset
`data/hotel_reviews.csv` contains 120 synthetic sample reviews. Required columns:
`review_id`, `hotel_branch`, `stay_month`, `rating`, `review_text`.

The data is synthetic and intended for demonstration/testing. Do not upload real personal or confidential guest information.

## Setup (Windows)
1. Install Python 3.10 or newer.
2. Extract the project ZIP and open the folder in VS Code or a terminal.
3. Create and activate a virtual environment:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   ```
4. Install packages:
   ```powershell
   pip install -r requirements.txt
   ```
5. Copy `.env.example` to `.env` and add your Groq API key:
   ```env
   GROQ_API_KEY=your_actual_key
   GROQ_MODEL=llama-3.3-70b-versatile
   ```
   Get an API key from the Groq Console. Never share or commit it.
6. Run:
   ```powershell
   streamlit run app.py
   ```
7. Open the local URL printed in the terminal (usually `http://localhost:8501`).

## AI workflow
1. Pandas reads and validates the CSV.
2. The app sends one review text at a time to Groq; it does not send the full CSV.
3. Common guest-name patterns are redacted before the API request.
4. The model returns JSON complaint objects.
5. Python checks each department and severity against the fixed lists and checks that the evidence phrase appears in the original review.
6. Pandas computes counts and groupings; the LLM is not used for totals, averages, filters, or counts.
7. A selected review can be sent for a management-response draft.

## Prompts
- `prompts/complaint_extraction.md`
- `prompts/management_response.md`

The prompt used in `app.py` follows the extraction prompt file. You can tune the prompt, but document one change and re-run the tests before claiming an improvement.

## Testing
Run offline unit tests (they import `core.py`, not the Streamlit UI):
```powershell
python -m unittest discover -s tests -v
```
See `test-log.md` for 10 documented test cases. These tests validate local parsing, routing, evidence checks, dataset validation, and privacy redaction without spending API credits. Also perform an end-to-end UI/API test with your own Groq key before submission; record the actual result rather than assuming it passed.

## Deploy to Streamlit Community Cloud
1. Push this folder to a GitHub repository.
2. In Streamlit Community Cloud, create an app from that repository and select `app.py`.
3. In the app settings, add Secrets:
   ```toml
   GROQ_API_KEY = "your_actual_key"
   GROQ_MODEL = "llama-3.3-70b-versatile"
   ```
4. Deploy and test using the included sample CSV. Never put the key in source code or GitHub.

## Repository structure
```text
hotel_review_complaint_extractor/
├── app.py
├── core.py
├── requirements.txt
├── README.md
├── .env.example
├── .gitignore
├── test-log.md
├── data/
│   └── hotel_reviews.csv
├── prompts/
│   ├── complaint_extraction.md
│   └── management_response.md
└── tests/
    └── test_extraction.py
```

## Responsible AI and limitations
- Use synthetic or public, non-confidential datasets only.
- The redaction helper covers common name patterns, not every possible name or identifier. Review data before uploading.
- Evidence matching is exact substring matching (case-insensitive); it may reject a valid paraphrased quote, by design.
- AI classification can be wrong. A human manager must review complaint routing, severity, and response drafts.
- The app does not admit legal liability or offer compensation in generated replies.
