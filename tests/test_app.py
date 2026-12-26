from pathlib import Path
from streamlit.testing.v1 import AppTest

def test_app_starts_and_lists_sample_documents():
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=20)
    assert not app.exception
    assert app.title[0].value == "CaseFlow"
    assert not app.button[0].disabled

def test_app_displays_mixed_success_and_failure(monkeypatch):
    import caseflow.llm
    import caseflow.workflow
    monkeypatch.setenv("OPENAI_API_KEY", "test-key")
    monkeypatch.setattr(caseflow.llm, "OpenAIProcessor", lambda key, model: object())
    monkeypatch.setattr(caseflow.workflow, "process_batch", lambda *args: [
        {"document": "good.txt", "processing_status": "success", "complaint": True},
        {"document": "bad.txt", "processing_status": "failed", "complaint": ""},
    ])
    original_read_bytes = Path.read_bytes

    def read_report(path):
        if path.name == "final_report.csv":
            return b"document,processing_status\n"
        return original_read_bytes(path)

    monkeypatch.setattr(Path, "read_bytes", read_report)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py")).run(timeout=20)
    app.button[0].click().run(timeout=20)
    assert not app.exception
    assert [metric.value for metric in app.metric] == ["2", "1", "1"]
