from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class PredictionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    latency_ms: float = Field(ge=0, le=60000)
    failed_checks: int = Field(ge=0, le=10)
    retry_count: int = Field(ge=0, le=100)
    queue_size: int = Field(ge=0, le=100000)
    provider_health: float = Field(ge=0, le=100)


class ApprovalReview(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["APPROVE", "REJECT"]
    reviewer: str = Field(min_length=2, max_length=100)
    comment: str = Field(min_length=5, max_length=500)
