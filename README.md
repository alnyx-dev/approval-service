# Approval Service

A microservice for content approval workflows before publication.

## Quick Start

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run database migrations
alembic upgrade head

# Start the server
uvicorn app.main:app --reload
```

### Docker

```bash
docker-compose up
```

This starts PostgreSQL and the API server with automatic migrations.

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/health` | Health check |
| GET | `/ready` | Readiness check |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests` | Create approval request |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests` | List approval requests |
| GET | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}` | Get approval request |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/approve` | Approve request |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/reject` | Reject request |
| POST | `/api/v1/workspaces/{workspace_id}/approval-requests/{request_id}/cancel` | Cancel request |

## Authentication

For local development, the service uses a stub authentication via HTTP headers:

| Header | Description | Required |
|--------|-------------|----------|
| `X-Workspace-Id` | Workspace identifier | Yes |
| `X-User-Id` | User identifier | Yes |
| `X-User-Actions` | Comma-separated list of permissions | No |

### Permissions

| Permission | Description |
|------------|-------------|
| `approval:read` | Read approval requests |
| `approval:create` | Create approval requests |
| `approval:decide` | Approve or reject requests |
| `approval:cancel` | Cancel requests |

### Example Request

```bash
curl -X POST http://localhost:8000/api/v1/workspaces/ws_1/approval-requests \
  -H "Content-Type: application/json" \
  -H "X-Workspace-Id: ws_1" \
  -H "X-User-Id: usr_1" \
  -H "X-User-Actions: approval:create,approval:read" \
  -H "Idempotency-Key: idem_123" \
  -d '{
    "source_type": "publication",
    "source_id": "pub_123",
    "title": "Instagram reel draft",
    "description": "Needs final approval",
    "reviewer_user_ids": ["usr_1", "usr_2"]
  }'
```

## Running Tests

```bash
pytest tests/ -v
```

## Project Structure

```
approval-service/
├── app/
│   ├── api/           # API route handlers
│   ├── core/          # Configuration and database setup
│   ├── middleware/     # Auth middleware
│   ├── models/        # SQLAlchemy models
│   ├── schemas/       # Pydantic schemas
│   └── services/      # Business logic
├── migrations/        # Alembic migrations
├── tests/
│   ├── integration/   # Integration tests
│   └── unit/          # Unit tests
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

## Development

### Adding New Features

1. Create or modify models in `app/models/`
2. Generate migration: `alembic revision --autogenerate -m "description"`
3. Apply migration: `alembic upgrade head`
4. Add API routes in `app/api/`
5. Add tests in `tests/`

### Code Style

The project uses `ruff` for linting and formatting:

```bash
ruff check .
ruff format .
```
