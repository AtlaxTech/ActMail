"""Small HTTP adapter: validate input, call a use case, shape a response."""
from __future__ import annotations

from fastapi import APIRouter, Request

from app.api.schemas import (
    ConfirmMemoryRequest,
    CreateRunRequest,
    DecisionRequest,
    MailboxStateRequest,
)
from app.bootstrap import DEFAULT_USER_ID
from app.domain.enums import ToolName
from app.domain.mailbox import (
    AssistantExecuteCommand,
    AssistantPlanCommand,
    ByokUpdate,
    DraftCommand,
    DraftCreate,
    DraftUpdate,
    MailAccountCreate,
    MessageTagCommand,
    MessageAskCommand,
    SendDecision,
    SmartFilterCreate,
    SmartFilterUpdate,
    SmartLabelCreate,
    SmartLabelUpdate,
    SnoozeCommand,
    TaskCreate,
    TaskUpdate,
)
from app.tools.reliability import FailureMode


router = APIRouter(prefix="/api")


def _service(request: Request):
    return request.app.state.container.service


def _mailbox(request: Request):
    return request.app.state.container.mailbox


@router.get("/emails")
def list_emails(request: Request) -> dict:
    return {"emails": _service(request).list_emails()}


@router.get("/emails/{email_id}")
def get_email(email_id: str, request: Request) -> dict:
    return {"email": _service(request).get_email(email_id)}


@router.get("/mailbox")
def get_mailbox(request: Request) -> dict:
    return {"mailbox": _mailbox(request).snapshot()}


@router.post("/mailbox/accounts", status_code=201)
def add_mailbox_account(payload: MailAccountCreate, request: Request) -> dict:
    return {"account": _mailbox(request).add_account(payload)}


@router.get("/mailbox/search")
def search_mailbox(request: Request, q: str = "") -> dict:
    return {"results": _mailbox(request).search(q)}


@router.patch("/mailbox/messages/{message_id}")
def update_mailbox_message(
    message_id: str, payload: MailboxStateRequest, request: Request
) -> dict:
    return {
        "state": _mailbox(request).update_message(
            message_id, **payload.model_dump(exclude_none=True)
        )
    }


@router.post("/mailbox/messages/{message_id}/snooze")
def snooze_mailbox_message(
    message_id: str, payload: SnoozeCommand, request: Request
) -> dict:
    return {"state": _mailbox(request).snooze_message(message_id, payload)}


@router.post("/mailbox/messages/{message_id}/labels")
def tag_mailbox_message(
    message_id: str, payload: MessageTagCommand, request: Request
) -> dict:
    return {"result": _mailbox(request).tag_message(message_id, payload)}


@router.post("/mailbox/messages/{message_id}/ask")
def ask_mailbox_message(
    message_id: str, payload: MessageAskCommand, request: Request
) -> dict:
    return {"result": _mailbox(request).ask_message(message_id, payload)}


@router.post("/mailbox/labels", status_code=201)
def create_smart_label(payload: SmartLabelCreate, request: Request) -> dict:
    return {"label": _mailbox(request).create_label(payload)}


@router.patch("/mailbox/labels/{label_id}")
def update_smart_label(
    label_id: str, payload: SmartLabelUpdate, request: Request
) -> dict:
    return {"label": _mailbox(request).update_label(label_id, payload)}


@router.delete("/mailbox/labels/{label_id}", status_code=204)
def delete_smart_label(label_id: str, request: Request) -> None:
    _mailbox(request).delete_label(label_id)


@router.post("/mailbox/filters", status_code=201)
def create_smart_filter(payload: SmartFilterCreate, request: Request) -> dict:
    return {"filter": _mailbox(request).create_filter(payload)}


@router.patch("/mailbox/filters/{filter_id}")
def update_smart_filter(
    filter_id: str, payload: SmartFilterUpdate, request: Request
) -> dict:
    return {"filter": _mailbox(request).update_filter(filter_id, payload)}


@router.delete("/mailbox/filters/{filter_id}", status_code=204)
def delete_smart_filter(filter_id: str, request: Request) -> None:
    _mailbox(request).delete_filter(filter_id)


@router.patch("/mailbox/tasks/{task_id}")
def update_mailbox_task(
    task_id: str, payload: TaskUpdate, request: Request
) -> dict:
    return {"task": _mailbox(request).update_task(task_id, payload)}


@router.post("/mailbox/tasks", status_code=201)
def create_mailbox_task(payload: TaskCreate, request: Request) -> dict:
    return {"task": _mailbox(request).create_task(payload)}


@router.delete("/mailbox/tasks/{task_id}", status_code=204)
def delete_mailbox_task(task_id: str, request: Request) -> None:
    _mailbox(request).delete_task(task_id)


@router.post("/mailbox/ai/refresh")
def refresh_mailbox_ai(request: Request) -> dict:
    return {"result": _mailbox(request).refresh_ai()}


@router.post("/mailbox/compose/generate")
def generate_mailbox_draft(payload: DraftCommand, request: Request) -> dict:
    return {"result": _mailbox(request).generate_draft(payload)}


@router.post("/mailbox/drafts", status_code=201)
def create_mailbox_draft(payload: DraftCreate, request: Request) -> dict:
    return {"draft": _mailbox(request).create_manual_draft(payload)}


@router.put("/mailbox/drafts/{draft_id}")
def update_mailbox_draft(
    draft_id: str, payload: DraftUpdate, request: Request
) -> dict:
    return {"draft": _mailbox(request).update_draft(draft_id, payload)}


@router.post("/mailbox/drafts/{draft_id}/review")
def review_mailbox_send(draft_id: str, request: Request) -> dict:
    return {"draft": _mailbox(request).review_send(draft_id)}


@router.post("/mailbox/drafts/{draft_id}/decision")
def decide_mailbox_send(
    draft_id: str, payload: SendDecision, request: Request
) -> dict:
    return {"draft": _mailbox(request).decide_send(draft_id, payload)}


@router.get("/mailbox/settings/provider")
def get_mailbox_provider(request: Request) -> dict:
    settings = request.app.state.container.mailbox_repository.get_provider_settings(
        include_secret=False
    )
    return {"provider": settings}


@router.put("/mailbox/settings/provider")
def update_mailbox_provider(payload: ByokUpdate, request: Request) -> dict:
    return {"provider": _mailbox(request).save_provider(payload)}


@router.post("/mailbox/settings/provider/test")
def test_mailbox_provider(request: Request) -> dict:
    return {"result": _mailbox(request).test_provider()}


@router.post("/mailbox/assistant/plans", status_code=201)
def plan_mailbox_assistant(
    payload: AssistantPlanCommand, request: Request
) -> dict:
    return {"plan": _mailbox(request).plan_assistant(payload)}


@router.post("/mailbox/assistant/plans/{plan_id}/execute")
def execute_mailbox_assistant(
    plan_id: str, payload: AssistantExecuteCommand, request: Request
) -> dict:
    return {
        "plan": _mailbox(request).execute_assistant(plan_id, payload.plan_hash)
    }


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
