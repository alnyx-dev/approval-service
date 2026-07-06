from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    publication = "publication"
    scenario = "scenario"
    edit = "edit"
    external = "external"


class ApprovalStatus(str, Enum):
    pending = "pending"
    approved = "approved"
    rejected = "rejected"
    cancelled = "cancelled"


class ReviewerResponse(BaseModel):
    reviewer_user_id: str


class ApprovalRequestCreate(BaseModel):
    source_type: SourceType
    source_id: str
    title: str = Field(..., max_length=500)
    description: Optional[str] = None
    reviewer_user_ids: list[str] = Field(..., min_length=1)


class ApprovalRequestResponse(BaseModel):
    id: str
    workspace_id: str
    source_type: SourceType
    source_id: str
    title: str
    description: Optional[str]
    status: ApprovalStatus
    created_by: str
    created_at: datetime
    updated_at: datetime
    decided_at: Optional[datetime]
    decided_by: Optional[str]
    reviewers: list[ReviewerResponse]

    class Config:
        from_attributes = True


class ApproveRequest(BaseModel):
    comment: Optional[str] = None


class RejectRequest(BaseModel):
    reason: str


class CancelRequest(BaseModel):
    reason: str


class PaginationParams(BaseModel):
    offset: int = Field(0, ge=0)
    limit: int = Field(20, ge=1, le=100)
    status: Optional[ApprovalStatus] = None
