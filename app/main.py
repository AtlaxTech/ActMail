"""ActMail FastAPI entry point and application factory."""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.routes import router
from app.application.service import (
    ActiveRunConflict,
    ApplicationError,
    InvalidRunState,
    RecoverableRunFailure,
    RunNotFound,
)
from app.bootstrap import AppContainer
from app.model.byok import ByokRequired, LiveAIUnavailable
from app.persistence.approval import ApprovalConflict
from app.persistence.fixtures import EmailNotFound
from app.workflow.permission import InvalidApprovalDecision


APP_DIR = Path(__file__).resolve().parent


def _error(
    *,
    status_code: int,
    code: str,
    message: str,
    retryable: bool = False,
    run_id: str | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "retryable": retryable,
                "run_id": run_id,
            }
        },
    )


def create_app(data_dir=None, *, failure_injector=None) -> FastAPI:
    application = FastAPI(
        title="ActMail",
        version="0.1.0",
        docs_url="/api/docs",
        redoc_url=None,
    )
    application.state.container = AppContainer(
        data_dir,
        failure_injector=failure_injector,
    )
    application.mount(
        "/static",
        StaticFiles(directory=APP_DIR / "static"),
        name="static",
    )
    templates = Jinja2Templates(directory=APP_DIR / "templates")

    @application.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'"
        )
        # ActMail is a local demo with no frontend build manifest. Prevent a
        # long-lived browser tab from silently combining a new HTML shell with
        # stale JavaScript or CSS after source edits.
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(RequestValidationError)
    async def validation_error(_request: Request, exc: RequestValidationError):
        first = exc.errors()[0] if exc.errors() else {}
        location = ".".join(str(part) for part in first.get("loc", []))
        message = f"invalid request at {location}: {first.get('msg', 'validation failed')}"
        return _error(status_code=422, code="REQUEST_VALIDATION_ERROR", message=message)

    @application.exception_handler(EmailNotFound)
    async def email_not_found(_request: Request, exc: EmailNotFound):
        return _error(status_code=404, code="EMAIL_NOT_FOUND", message=f"email {exc.args[0]} does not exist")

    @application.exception_handler(RunNotFound)
    async def run_not_found(_request: Request, exc: RunNotFound):
        return _error(status_code=404, code=exc.code, message=str(exc), run_id=exc.run_id)

    @application.exception_handler(ActiveRunConflict)
    @application.exception_handler(InvalidRunState)
    async def run_conflict(_request: Request, exc: ApplicationError):
        return _error(status_code=409, code=exc.code, message=str(exc), run_id=exc.run_id)

    @application.exception_handler(RecoverableRunFailure)
    async def recoverable_run_failure(_request: Request, exc: RecoverableRunFailure):
        return _error(
            status_code=503,
            code=exc.code,
            message=str(exc),
            retryable=exc.retryable,
            run_id=exc.run_id,
        )

    @application.exception_handler(InvalidApprovalDecision)
    @application.exception_handler(ApprovalConflict)
    async def approval_conflict(_request: Request, exc: Exception):
        return _error(status_code=409, code="APPROVAL_CONFLICT", message=str(exc))

    @application.exception_handler(ByokRequired)
    async def byok_required(_request: Request, exc: ByokRequired):
        return _error(status_code=409, code="BYOK_REQUIRED", message=str(exc))

    @application.exception_handler(LiveAIUnavailable)
    async def live_ai_unavailable(_request: Request, exc: LiveAIUnavailable):
        return _error(
            status_code=503,
            code="LIVE_AI_UNAVAILABLE",
            message=str(exc),
            retryable=True,
        )

    @application.exception_handler(ValueError)
    async def invalid_value(_request: Request, exc: ValueError):
        return _error(status_code=422, code="INVALID_VALUE", message=str(exc))

    @application.exception_handler(Exception)
    async def unexpected_error(_request: Request, _exc: Exception):
        # Internal logs keep the traceback through the ASGI server.  The HTTP
        # boundary returns no paths, SQL, provider payloads, or stack frames.
        return _error(
            status_code=500,
            code="INTERNAL_ERROR",
            message="An unexpected internal error occurred.",
            retryable=False,
        )

    @application.get("/health")
    def health() -> dict:
        provider = application.state.container.mailbox_repository.get_provider_settings(
            include_secret=False
        )
        return {
            "status": "ok",
            "model": (provider or {}).get("model", "fake-model-v1"),
            "mode": "live-byok" if (provider or {}).get("configured") else "offline-baseline",
        }

    @application.get("/", response_class=HTMLResponse)
    def index(request: Request):
        return templates.TemplateResponse(request=request, name="index.html")

    application.include_router(router)
    return application


app = create_app()
