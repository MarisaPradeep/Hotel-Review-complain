# Test Log — AI-22 Hotel Review Complaint Extractor

The following are offline validation tests for the deterministic Python checks. They do not call Groq and therefore do not prove live model/API accuracy. Run them with `python -m unittest discover -s tests -v`.

| # | Test input / scenario | Expected result | Status |
|---|---|---|---|
| 1 | Valid Housekeeping complaint with exact evidence phrase | Complaint retained | To run |
| 2 | Evidence phrase absent from original review | Complaint rejected | To run |
| 3 | Department outside the fixed five-item list | Complaint rejected | To run |
| 4 | Severity outside Low/Medium/High | Complaint rejected | To run |
| 5 | Fully positive review with empty complaints list | No complaint rows | To run |
| 6 | JSON object with no complaints key | Empty complaint list | To run |
| 7 | Plain valid JSON response | JSON parsed | To run |
| 8 | JSON wrapped in Markdown code fence | JSON parsed | To run |
| 9 | Review contains an honorific + guest name | Name pattern redacted | To run |
| 10 | Dataset contains all required columns and valid rating | Dataset accepted | To run |

## Required live tests before submission
1. Run the app with a valid Groq API key and process the sample CSV.
2. Confirm the fully positive review yields no complaints.
3. Test a review with five different complaint types and check each evidence phrase.
4. Test an invalid/missing API key and record the visible error.
5. Test an invalid/empty CSV and record the visible validation message.

Do not change `To run` to `Pass` until you execute the tests. Record the actual outcome and date.

## Prompt improvement record
Baseline prompt: the extraction prompt in `prompts/complaint_extraction.md`.

One proposed prompt change to test: add the instruction “If one sentence contains multiple distinct problems, return one complaint object for each problem, each with its own exact evidence phrase.”

Re-test the five-complaint review before/after the change. Report whether the number of correctly evidenced and correctly routed complaints improved; do not claim improvement without measured results.
