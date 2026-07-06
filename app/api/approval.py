from fastapi import APIRouter, Depends, Header, HTTPException, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.middleware.auth import require_permission
from app.schemas.approval import (
    ApproveRequest,
    ApprovalRequestCreate,
    ApprovalRequestResponse,
    CancelRequest,
    RejectRequest,
    ReviewerResponse,
)
from app.services.approval import ApprovalService

router = APIRouter(prefix="/api/v1/workspaces/{workspace_id}/approval-requests")


@router.post("", response_model=ApprovalRequestResponse, status_code=201)
async def create_approval_request(
    workspace_id: str,
    body: ApprovalRequestCreate,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key"),
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:create")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    req = await service.create_request(
        workspace_id=workspace_id,
        source_type=body.source_type.value,
        source_id=body.source_id,
        title=body.title,
        description=body.description,
        reviewer_user_ids=body.reviewer_user_ids,
        created_by=request.state.user_id,
        idempotency_key=idempotency_key,
    )
    return _to_response(req)


@router.get("", response_model=list[ApprovalRequestResponse])
async def list_approval_requests(
    workspace_id: str,
    request: Request,
    offset: int = 0,
    limit: int = 20,
    status: str | None = None,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:read")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    reqs = await service.list_requests(workspace_id, offset, limit, status)
    return [_to_response(r) for r in reqs]


@router.get("/{request_id}", response_model=ApprovalRequestResponse)
async def get_approval_request(
    workspace_id: str,
    request_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:read")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    req = await service.get_request(workspace_id, request_id)
    if not req:
        raise HTTPException(status_code=404, detail="Approval request not found")
    return _to_response(req)


@router.post("/{request_id}/approve", response_model=ApprovalRequestResponse)
async def approve_approval_request(
    workspace_id: str,
    request_id: str,
    body: ApproveRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:decide")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    req = await service.approve_request(
        workspace_id, request_id, request.state.user_id, body.comment
    )
    return _to_response(req)


@router.post("/{request_id}/reject", response_model=ApprovalRequestResponse)
async def reject_approval_request(
    workspace_id: str,
    request_id: str,
    body: RejectRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:decide")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    req = await service.reject_request(
        workspace_id, request_id, request.state.user_id, body.reason
    )
    return _to_response(req)


@router.post("/{request_id}/cancel", response_model=ApprovalRequestResponse)
async def cancel_approval_request(
    workspace_id: str,
    request_id: str,
    body: CancelRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _=Depends(require_permission("approval:cancel")),
):
    if workspace_id != request.state.workspace_id:
        raise HTTPException(status_code=403, detail="Workspace mismatch")

    service = ApprovalService(db)
    req = await service.cancel_request(
        workspace_id, request_id, request.state.user_id, body.reason
    )
    return _to_response(req)


def _to_response(req) -> ApprovalRequestResponse:
    return ApprovalRequestResponse(
        id=req.id,
        workspace_id=req.workspace_id,
        source_type=req.source_type,
        source_id=req.source_id,
        title=req.title,
        description=req.description,
        status=req.status,
        created_by=req.created_by,
        created_at=req.created_at,
        updated_at=req.updated_at,
        decided_at=req.decided_at,
        decided_by=req.decided_by,
        reviewers=[ReviewerResponse(reviewer_user_id=r.reviewer_user_id) for r in req.reviewers],
    )
