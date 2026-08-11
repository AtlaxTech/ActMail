"""Small HTTP adapter: validate input, call a use case, shape a response."""
from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.schemas import ConfirmMemoryRequest, CreateRunRequest, DecisionRequest
from app.bootstrap import DEFAULT_USER_ID
from app.domain.enums import ToolName
from app.tools.reliability import FailureMode


router = APIRouter(prefix="/api")


def _service(request: Request):
    return request.app.state.container.service


@router.get("/emails")
def list_emails(request: Request) -> dict:
    return {"emails": _service(request).list_emails()}


@router.get("/emails/{email_id}")
def get_email(email_id: str, request: Request) -> dict:
    return {"email": _service(request).get_email(email_id)}


@router.get("/work-brief")
def get_work_brief(request: Request) -> dict:
    return {"brief": _service(request).get_work_brief()}


@router.post("/work-brief/prepare")
def prepare_work_brief(request: Request) -> dict:
    return {
        "brief": _service(request).prepare_work_brief(user_id=DEFAULT_USER_ID)
    }


@router.post("/runs", status_code=201)
def create_run(payload: CreateRunRequest, request: Request) -> dict:
    return {"run": _service(request).create_run(**payload.model_dump())}


@router.get("/runs/{run_id}")
def get_run(run_id: str, request: Request) -> dict:
    return {"run": _service(request).get_run(run_id)}


@router.get("/runs/{run_id}/events")
def get_events(run_id: str, request: Request) -> dict:
    return {"events": _service(request).events(run_id)}


@router.post("/runs/{run_id}/decision")
def decide(run_id: str, payload: DecisionRequest, request: Request) -> dict:
    return {
        "run": _service(request).decide(run_id=run_id, **payload.model_dump())
    }


@router.post("/runs/{run_id}/retry")
def retry(run_id: str, request: Request) -> dict:
    return {"run": _service(request).retry(run_id)}


@router.get("/memories")
def list_memories(request: Request, user_id: str = DEFAULT_USER_ID) -> dict:
    return {"memories": _service(request).list_memories(user_id)}


@router.post("/memories", status_code=201)
def confirm_memory(payload: ConfirmMemoryRequest, request: Request) -> dict:
    return {"memory": _service(request).confirm_memory(**payload.model_dump())}


@router.post("/demo/reset")
def reset_demo(request: Request) -> dict:
    request.app.state.container.reset_demo()
    return {
        "status": "reset",
        "email_count": len(_service(request).list_emails()),
        "memory_count": len(_service(request).list_memories(DEFAULT_USER_ID)),
    }


@router.post("/demo/fail-next-calendar")
def fail_next_calendar(request: Request) -> dict:
    """Arm the visible manual-recovery demo; no production adapter exists."""
    request.app.state.container.failure_injector.replace(
        ToolName.CALENDAR_CREATE_EVENT,
        [
            FailureMode.TRANSIENT_BEFORE_EFFECT,
            FailureMode.TRANSIENT_BEFORE_EFFECT,
        ],
    )
    return {
        "status": "armed",
        "tool": ToolName.CALENDAR_CREATE_EVENT,
        "automatic_failures": 2,
    }
