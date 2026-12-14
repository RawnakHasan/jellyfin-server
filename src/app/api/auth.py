from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse


class BearerAuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, api_token: str | None) -> None:
        super().__init__(app)
        self.api_token = api_token

    async def dispatch(self, request: Request, call_next):
        if (
            self.api_token
            and request.url.path != "/api/health"
            and not request.headers.get("Authorization") == f"Bearer {self.api_token}"
        ):
            return JSONResponse(
                status_code=401,
                content={
                    "error": {
                        "code": "UNAUTHORIZED",
                        "message": "Bearer authentication is required",
                        "details": {},
                    }
                },
            )
        return await call_next(request)
