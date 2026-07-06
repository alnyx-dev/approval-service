from fastapi import Request, HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware


class AuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        if request.url.path in ("/health", "/ready"):
            return await call_next(request)

        workspace_id = request.headers.get("X-Workspace-Id")
        user_id = request.headers.get("X-User-Id")
        user_actions = request.headers.get("X-User-Actions", "")

        if not workspace_id or not user_id:
            return JSONResponse(
                status_code=401,
                content={"detail": "Missing required headers: X-Workspace-Id, X-User-Id"},
            )

        request.state.workspace_id = workspace_id
        request.state.user_id = user_id
        request.state.user_actions = [
            a.strip() for a in user_actions.split(",") if a.strip()
        ]

        response = await call_next(request)
        return response


def require_permission(permission: str):
    async def dependency(request: Request):
        if permission not in request.state.user_actions:
            raise HTTPException(
                status_code=403,
                detail=f"Missing permission: {permission}",
            )
    return dependency
