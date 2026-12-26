# CaseFlow: AI-Powered Document Processing

A Streamlit capstone that processes a batch of customer case documents with separate LLM calls for structured extraction, a customer email draft, and an internal summary.

## Setup (Windows PowerShell)

From this directory, using Python 3.10 or newer:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set `OPENAI_API_KEY` in `.env`, or enter it in the app. Optionally set `OPENAI_MODEL`; the default is `gpt-4o-mini`. The model must support OpenAI structured outputs. An OpenAI account, API access, and applicable billing are required.

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

These commands use the project environment directly, so activating it is not required.
Alternatively, to use `streamlit` directly, activate the environment in each new
PowerShell terminal before running the app:

```powershell
cd C:\Python\ai-document-processing-capstone
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

## Use

1. Add UTF-8 `.txt`, text-based `.pdf`, or `.docx` files directly to `data/`. The sample files are fictional.
2. Open the app, check the file list and model, and select **Process documents**.
3. Review the report and individual outputs in `output/`. The app drafts emails; it does not send them.

The workflow extracts and validates a `CaseData` Pydantic object, then generates a customer email for confirmed complaints and a structured `CaseSummary` for every document. Unknown booleans and facts are stored as `null`; documents that are not confirmed complaints do not get an email. Next actions in summaries are recommendations, not claims that actions occurred. The model may still make mistakes; review all outputs against the original before use.

Each run overwrites `output/final_report.csv` with that run's results, including per-document failures. Output files use unique run-specific names; the report maps each source to its files. Previous output files remain on disk until manually removed. Reports protect spreadsheet formula prefixes by adding an apostrophe to potentially dangerous cell values. Delete old outputs when no longer needed.

## Privacy and limitations

Processing sends the complete extracted document and extracted case data to OpenAI. Only process data you are authorized to share; consult your organization's privacy requirements and the provider's data policies. The API key is not written to the output, and `.env` and `output/` are excluded from Git. Outputs and the report contain personal information in plaintext; restrict access and do not commit them. Prompt instructions and structured outputs reduce, but do not eliminate, hallucinations or prompt injection.

PDFs must contain extractable text; image-only scans need OCR, which is not included. DOCX paragraphs and table text are read; images and other embedded objects are not. Files are processed sequentially and failures are isolated per document. No model calls are made for unreadable files. Errors are deliberately generic to avoid logging document contents or credentials. Unsupported files are ignored. Model/API limits, costs, and network availability apply.

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Tests use a fake processor and do not call the API. A live run requires an API key; never put real customer documents or secrets in a test.
