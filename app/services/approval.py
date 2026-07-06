import json
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.models.approval import ApprovalRequest, ApprovalReviewer, AuditLog, OutboxEvent


class ApprovalService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_request(
        self,
        workspace_id: str,
        source_type: str,
        source_id: str,
        title: str,
        description: str | None,
        reviewer_user_ids: list[str],
        created_by: str,
        idempotency_key: str | None = None,
    ) -> ApprovalRequest:
        if idempotency_key:
            existing = await self._get_by_idempotency_key(workspace_id, idempotency_key)
            if existing:
                return existing

        request = ApprovalRequest(
            workspace_id=workspace_id,
            source_type=source_type,
            source_id=source_id,
            title=title,
            description=description,
            created_by=created_by,
            idempotency_key=idempotency_key,
        )
        self.db.add(request)
        await self.db.flush()

        for user_id in reviewer_user_ids:
            reviewer = ApprovalReviewer(request_id=request.id, reviewer_user_id=user_id)
            self.db.add(reviewer)

        await self.db.flush()

        await self._add_audit_log(request.id, created_by, "created", None)
        await self._add_outbox_event(
            "approval_request.created",
            {
                "request_id": request.id,
                "workspace_id": workspace_id,
                "source_type": source_type,
                "source_id": source_id,
                "created_by": created_by,
            },
        )

        await self.db.refresh(request, ["reviewers"])
        return request

    async def list_requests(
        self,
        workspace_id: str,
        offset: int = 0,
        limit: int = 20,
        status: str | None = None,
    ) -> list[ApprovalRequest]:
        query = (
            select(ApprovalRequest)
            .options(selectinload(ApprovalRequest.reviewers))
            .where(ApprovalRequest.workspace_id == workspace_id)
            .order_by(ApprovalRequest.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        if status:
            query = query.where(ApprovalRequest.status == status)
        result = await self.db.execute(query)
        return list(result.scalars().unique().all())

    async def get_request(self, workspace_id: str, request_id: str) -> ApprovalRequest | None:
        query = (
            select(ApprovalRequest)
            .options(selectinload(ApprovalRequest.reviewers))
            .where(
                ApprovalRequest.workspace_id == workspace_id,
                ApprovalRequest.id == request_id,
            )
        )
        result = await self.db.execute(query)
        return result.scalars().unique().one_or_none()

    async def approve_request(
        self, workspace_id: str, request_id: str, actor_user_id: str, comment: str | None = None
    ) -> ApprovalRequest:
        request = await self._get_for_update(workspace_id, request_id)
        self._validate_transition(request, "approved")
        request.status = "approved"
        request.decided_at = datetime.now(timezone.utc)
        request.decided_by = actor_user_id
        await self.db.flush()
        await self._add_audit_log(request_id, actor_user_id, "approved", comment)
        await self._add_outbox_event(
            "approval_request.approved",
            {"request_id": request_id, "workspace_id": workspace_id, "comment": comment},
        )
        await self.db.refresh(request, ["reviewers"])
        return request

    async def reject_request(
        self, workspace_id: str, request_id: str, actor_user_id: str, reason: str
    ) -> ApprovalRequest:
        request = await self._get_for_update(workspace_id, request_id)
        self._validate_transition(request, "rejected")
        request.status = "rejected"
        request.decided_at = datetime.now(timezone.utc)
        request.decided_by = actor_user_id
        await self.db.flush()
        await self._add_audit_log(request_id, actor_user_id, "rejected", reason)
        await self._add_outbox_event(
            "approval_request.rejected",
            {"request_id": request_id, "workspace_id": workspace_id, "reason": reason},
        )
        await self.db.refresh(request, ["reviewers"])
        return request

    async def cancel_request(
        self, workspace_id: str, request_id: str, actor_user_id: str, reason: str
    ) -> ApprovalRequest:
        request = await self._get_for_update(workspace_id, request_id)
        self._validate_transition(request, "cancelled")
        request.status = "cancelled"
        request.decided_at = datetime.now(timezone.utc)
        request.decided_by = actor_user_id
        await self.db.flush()
        await self._add_audit_log(request_id, actor_user_id, "cancelled", reason)
        await self._add_outbox_event(
            "approval_request.cancelled",
            {"request_id": request_id, "workspace_id": workspace_id, "reason": reason},
        )
        await self.db.refresh(request, ["reviewers"])
        return request

    async def _get_by_idempotency_key(self, workspace_id: str, idempotency_key: str) -> ApprovalRequest | None:
        query = (
            select(ApprovalRequest)
            .options(selectinload(ApprovalRequest.reviewers))
            .where(
                ApprovalRequest.workspace_id == workspace_id,
                ApprovalRequest.idempotency_key == idempotency_key,
            )
        )
        result = await self.db.execute(query)
        return result.scalars().unique().one_or_none()

    async def _get_for_update(self, workspace_id: str, request_id: str) -> ApprovalRequest:
        request = await self.get_request(workspace_id, request_id)
        if not request:
            raise HTTPException(status_code=404, detail="Approval request not found")
        return request

    def _validate_transition(self, request: ApprovalRequest, new_status: str) -> None:
        terminal_states = {"approved", "rejected", "cancelled"}
        if request.status in terminal_states:
            raise HTTPException(
                status_code=409,
                detail=f"Cannot transition from {request.status} to {new_status}",
            )

    async def _add_audit_log(
        self, request_id: str, actor_user_id: str, action: str, payload: str | None
    ) -> None:
        log = AuditLog(
            request_id=request_id,
            actor_user_id=actor_user_id,
            action=action,
            payload=payload,
        )
        self.db.add(log)
        await self.db.flush()

    async def _add_outbox_event(self, event_type: str, payload: dict) -> None:
        event = OutboxEvent(
            event_type=event_type,
            payload=json.dumps(payload),
        )
        self.db.add(event)
        await self.db.flush()
