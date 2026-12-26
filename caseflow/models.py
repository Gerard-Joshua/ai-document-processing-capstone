from pydantic import BaseModel, ConfigDict, Field


class CaseData(BaseModel):
    """Facts extracted from a source document; null means not stated."""
    model_config = ConfigDict(extra="forbid")
    customer_name: str | None
    email: str | None
    phone_number: str | None
    complaint_category: str | None
    issue_description: str | None
    resolution_provided: str | None
    complaint: bool | None
    escalation_required: bool | None
    supporting_document_available: bool | None
    overall_case_status: str | None


class CaseSummary(BaseModel):
    model_config = ConfigDict(extra="forbid")
    case_overview: str = Field(description="Concise factual overview")
    key_issue: str
    action_taken: str
    current_status: str
    recommended_next_action: str
