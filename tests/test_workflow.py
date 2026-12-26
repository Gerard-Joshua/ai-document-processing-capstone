import csv
import json
from pathlib import Path
from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
from caseflow.ingestion import discover_documents, extract_text
from caseflow.models import CaseData, CaseSummary
from caseflow.workflow import process_batch

def case(complaint=True):
    return CaseData(
        customer_name="=HYPERLINK(\"bad\")",
        email=None,
        phone_number=None,
        complaint_category="Delivery",
        issue_description="Late delivery",
        resolution_provided=None,
        complaint=complaint,
        escalation_required=None,
        supporting_document_available=None,
        overall_case_status="Open",
    )

class FakeProcessor:
    def __init__(self):
        self.calls = []

    def extract(self, text):
        self.calls.append(("extract", text))
        if "API failure" in text:
            raise RuntimeError("sensitive content should not appear in report")
        return case(complaint=None if "Unknown complaint" in text else True)

    def email(self, text, extracted):
        self.calls.append(("email", text))
        assert extracted.issue_description == "Late delivery"
        return "Subject: Your case\nWe are reviewing your issue."

    def summary(self, text, extracted):
        self.calls.append(("summary", text))
        return CaseSummary(
            case_overview="Delivery case",
            key_issue=extracted.issue_description,
            action_taken="Not stated",
            current_status="Open",
            recommended_next_action="Review the case.",
        )

def test_txt_and_docx_ingestion_and_discovery(tmp_path):
    (tmp_path / "case.TXT").write_text("First case", encoding="utf-8")
    (tmp_path / "ignore.csv").write_text("ignore", encoding="utf-8")
    document = Document()
    document.add_paragraph("Second case")
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Status"
    table.cell(0, 1).text = "Open"
    document.save(tmp_path / "case.docx")
    assert {path.name for path in discover_documents(tmp_path)} == {"case.TXT", "case.docx"}
    assert extract_text(tmp_path / "case.TXT") == "First case"
    assert "Status | Open" in extract_text(tmp_path / "case.docx")

def test_batch_isolates_errors_and_writes_validated_outputs(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "a.txt").write_text("First complaint", encoding="utf-8")
    (data / "b.txt").write_text("API failure", encoding="utf-8")
    (data / "c.txt").write_text("Unknown complaint", encoding="utf-8")
    (data / "d.txt").write_text("", encoding="utf-8")
    processor = FakeProcessor()
    output = tmp_path / "output"
    results = process_batch(data, output, processor)
    assert [row["processing_status"] for row in results] == [
        "success", "failed", "success", "failed"
    ]
    assert [name for name, _ in processor.calls] == [
        "extract", "email", "summary", "extract", "extract", "summary"
    ]
    assert "sensitive content" not in results[1]["error"]
    first = results[0]
    extracted = json.loads((output / first["structured_data_file"]).read_text(encoding="utf-8"))
    assert extracted["complaint"] is True
    assert extracted["escalation_required"] is None
    assert "Subject:" in (output / first["customer_email_file"]).read_text(encoding="utf-8")
    summary = json.loads((output / first["case_summary_file"]).read_text(encoding="utf-8"))
    assert set(summary) == {
        "case_overview", "key_issue", "action_taken", "current_status", "recommended_next_action"
    }
    assert results[2]["customer_email_file"] == ""
    with (output / "final_report.csv").open(encoding="utf-8-sig", newline="") as file:
        report = list(csv.DictReader(file))
    assert len(report) == 4
    assert report[0]["customer_name"].startswith("'=")
    assert report[1]["structured_data_file"] == ""

def test_unreadable_pdf_does_not_stop_batch(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    writer = PdfWriter()
    writer.add_blank_page(width=100, height=100)
    writer.write(data / "blank.pdf")
    (data / "good.txt").write_text("Complaint", encoding="utf-8")
    results = process_batch(data, tmp_path / "output", FakeProcessor())
    assert [row["processing_status"] for row in results] == ["failed", "success"]

def test_extract_text_from_text_based_pdf(tmp_path):
    writer = PdfWriter()
    page = writer.add_blank_page(width=200, height=200)
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"),
        NameObject("/Subtype"): NameObject("/Type1"),
        NameObject("/BaseFont"): NameObject("/Helvetica"),
    })
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})
    })
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 12 Tf 10 100 Td (PDF complaint) Tj ET")
    page[NameObject("/Contents")] = content
    path = tmp_path / "case.pdf"
    writer.write(path)
    assert "PDF complaint" in extract_text(path)

def test_new_runs_have_distinct_output_paths(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    (data / "case.txt").write_text("Complaint", encoding="utf-8")
    output = tmp_path / "output"
    first = process_batch(data, output, FakeProcessor())[0]
    second = process_batch(data, output, FakeProcessor())[0]
    assert first["structured_data_file"] != second["structured_data_file"]
    assert (output / first["structured_data_file"]).exists()
    assert (output / second["structured_data_file"]).exists()
