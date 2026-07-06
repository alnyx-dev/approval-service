# Design Document - Approval Service

## Overview

The Approval Service manages content approval workflows. It handles creation, review, and decision-making for approval requests before content publication.

## Data Model

### Core Tables

#### `approval_requests`
Primary entity storing approval workflow state.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID string | Primary key |
| `workspace_id` | UUID string | Workspace identifier (multi-tenant isolation) |
| `source_type` | Enum | Type of content (publication, scenario, edit, external) |
| `source_id` | String | External identifier of content being approved |
| `title` | String | Human-readable title |
| `description` | Text | Optional detailed description |
| `status` | Enum | Current state (pending, approved, rejected, cancelled) |
| `created_by` | UUID string | User who created the request |
| `created_at` | Timestamp | Creation time |
| `updated_at` | Timestamp | Last update time |
| `decided_at` | Timestamp | Time of final decision |
| `decided_by` | UUID string | User who made the decision |
| `idempotency_key` | String | Unique key for idempotent operations |

#### `approval_reviewers`
Many-to-many relationship between requests and reviewers.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID string | Primary key |
| `request_id` | UUID string | FK to approval_requests |
| `reviewer_user_id` | UUID string | External user identifier |
| `created_at` | Timestamp | When reviewer was assigned |

#### `audit_logs`
Immutable audit trail of all changes.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID string | Primary key |
| `request_id` | UUID string | FK to approval_requests |
| `actor_user_id` | UUID string | User who performed action |
| `action` | String | Action type (created, approved, rejected, cancelled) |
| `payload` | Text | Optional JSON payload (comment, reason) |
| `created_at` | Timestamp | When action occurred |

#### `outbox_events`
Integration events for future service communication.

| Column | Type | Description |
|--------|------|-------------|
| `id` | UUID string | Primary key |
| `event_type` | String | Event type (approval_request.created, etc.) |
| `payload` | Text | JSON event payload |
| `created_at` | Timestamp | When event was created |
| `published_at` | Timestamp | When event was published |

## State Machine

```
                    ┌─────────┐
                    │ pending │
                    └────┬────┘
                         │
        ┌────────────────┼────────────────┐
        │                │                │
        v                v                v
   ┌─────────┐    ┌───────────┐    ┌───────────┐
   │approved │    │ rejected  │    │ cancelled │
   └─────────┘    └───────────┘    └───────────┘
```

- **pending** → approved, rejected, cancelled
- **approved** → (terminal)
- **rejected** → (terminal)
- **cancelled** → (terminal)

Terminal states cannot be changed. Attempting to transition from a terminal state returns HTTP 409 Conflict.

## Multi-Tenant Isolation

Every query filters by `workspace_id`. This isolation is enforced at:

1. **API Layer**: All endpoints validate `workspace_id` from URL matches `X-Workspace-Id` header
2. **Service Layer**: All database queries include `workspace_id` filter
3. **Database Level**: Indexes on `workspace_id` for performance

## Idempotency

Requests with `Idempotency-Key` header are idempotent:

1. First request creates the approval request and stores the key
2. Subsequent requests with the same key return the existing request
3. Unique constraint on `(workspace_id, idempotency_key)` prevents duplicates

## Audit Trail

Every state-changing operation writes to `audit_logs`:
- Creation: `created` action
- Approval: `approved` action with optional comment
- Rejection: `rejected` action with reason
- Cancellation: `cancelled` action with reason

## Integration Events (Outbox Pattern)

Events are written to `outbox_events` table in the same transaction as state changes:

- `approval_request.created`
- `approval_request.approved`
- `approval_request.rejected`
- `approval_request.cancelled`

A separate publisher process (not implemented) would poll this table and send events to message queues.

## Security Considerations

1. **No secrets in logs/responses**: API responses, logs, and events never contain sensitive data
2. **Workspace isolation**: Queries always filter by workspace_id
3. **Permission checks**: Each endpoint requires specific permission
4. **Input validation**: Pydantic schemas validate all inputs

## Known Compromises

1. **SQLite for local development**: Uses SQLite instead of PostgreSQL for simplicity. Production should use PostgreSQL.
2. **Auth stub**: Header-based auth for development. Production should use JWT/OAuth2.
3. **No outbox publisher**: Events are written but not published. Production needs a publisher process.
4. **No optimistic locking**: Concurrent updates to same request may cause race conditions. Consider adding version column for production.
