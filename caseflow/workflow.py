import csv
import logging
import uuid
from pathlib import Path
from typing import Protocol
from caseflow.ingestion import discover_documents, extract_text
from caseflow.models import CaseData, CaseSummary

logger = logging.getLogger(__name__)

class Processor(Protocol):
    def extract(self, text: str) -> CaseData: ...
    def email(self, text: str, case: CaseData) -> str: ...
    def summary(self, text: str, case: CaseData) -> CaseSummary: ...

REPORT_FIELDS = [
    "document", "processing_status", "error", "customer_name", "email",
    "phone_number", "complaint_category", "issue_description",
    "resolution_provided", "complaint", "escalation_required",
    "supporting_document_available", "overall_case_status",
    "structured_data_file", "customer_email_file", "case_summary_file",
]

def _csv_safe(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    if text.startswith(("\t", "\r", "\n")) or text.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + text
    return text

def process_batch(data_dir: Path, output_dir: Path, processor: Processor) -> list[dict]:
    documents = discover_documents(data_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    for folder in ("structured_data", "customer_emails", "case_summaries"):
        (output_dir / folder).mkdir(exist_ok=True)
    run_id = uuid.uuid4().hex
    results: list[dict] = []
    for index, path in enumerate(documents, start=1):
        row = dict.fromkeys(REPORT_FIELDS, "")
        row["document"] = path.name
        stage = "document reading"
        try:
            text = extract_text(path)
            stage = "structured extraction"
            case = processor.extract(text)
            stage = "email generation"
            email = processor.email(text, case) if case.complaint is True else None
            stage = "summary generation"
            summary = processor.summary(text, case)

            # Run-specific names prevent collisions and old results being mistaken for this run.
            stage = "output writing"
            name = f"{run_id}_{index:04d}"
            data_file = Path("structured_data") / f"{name}.json"
            summary_file = Path("case_summaries") / f"{name}.json"
            (output_dir / data_file).write_text(
                case.model_dump_json(indent=2), encoding="utf-8"
            )
            (output_dir / summary_file).write_text(
                summary.model_dump_json(indent=2), encoding="utf-8"
            )
            row.update(case.model_dump())
            row["structured_data_file"] = data_file.as_posix()
            row["case_summary_file"] = summary_file.as_posix()
            if email is not None:
                email_file = Path("customer_emails") / f"{name}.txt"
                (output_dir / email_file).write_text(email, encoding="utf-8")
                row["customer_email_file"] = email_file.as_posix()
            row["processing_status"] = "success"
            
        except Exception as exc:
            # Per-file isolation: never log document text, model output, or API credentials.
            logger.error("Processing failed for %s during %s (%s)", path.name, stage, type(exc).__name__)
            row = dict.fromkeys(REPORT_FIELDS, "")
            row["document"] = path.name
            row["processing_status"] = "failed"
            row["error"] = f"{type(exc).__name__} during {stage}; check file and API configuration"
        results.append(row)

    report_path = output_dir / "final_report.csv"
    with report_path.open("w", encoding="utf-8-sig", newline="") as report:
        writer = csv.DictWriter(report, fieldnames=REPORT_FIELDS)
        writer.writeheader()
        writer.writerows({key: _csv_safe(row[key]) for key in REPORT_FIELDS} for row in results)
    return results
