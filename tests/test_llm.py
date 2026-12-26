import json
import httpx
from openai import OpenAI
from caseflow.llm import OpenAIProcessor

def test_openai_workflow_uses_separate_structured_requests():
    requests = []
    case = {
        "customer_name": "Maya",
        "email": None,
        "phone_number": None,
        "complaint_category": "Product",
        "issue_description": "Not charging",
        "resolution_provided": None,
        "complaint": True,
        "escalation_required": None,
        "supporting_document_available": None,
        "overall_case_status": "Open",
    }
    summary = {
        "case_overview": "A product case.",
        "key_issue": "Not charging.",
        "action_taken": "Not stated",
        "current_status": "Open",
        "recommended_next_action": "Review the issue.",
    }

    def handle(request):
        body = json.loads(request.content)
        requests.append(body)
        content = [json.dumps(case), "Subject: Your case", json.dumps(summary)][len(requests) - 1]
        return httpx.Response(200, json={
            "id": "test", "object": "chat.completion", "created": 0, "model": "test",
            "choices": [{"index": 0, "finish_reason": "stop",
                         "message": {"role": "assistant", "content": content}}],
        })

    processor = OpenAIProcessor("test-key", "test-model")
    processor.client = OpenAI(
        api_key="test-key", http_client=httpx.Client(transport=httpx.MockTransport(handle))
    )
    extracted = processor.extract("The product is not charging.")
    email = processor.email("The product is not charging.", extracted)
    result = processor.summary("The product is not charging.", extracted)
    assert extracted.complaint is True
    assert email.startswith("Subject:")
    assert result.current_status == "Open"
    assert len(requests) == 3
    assert requests[0]["response_format"]["type"] == "json_schema"
    assert "response_format" not in requests[1]
    assert requests[2]["response_format"]["type"] == "json_schema"
    assert json.loads(requests[1]["messages"][1]["content"])["extracted_case"]["customer_name"] == "Maya"
