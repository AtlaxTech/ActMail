"""Product-level contracts for the AI-native mailbox demo."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app
from app.model.base import ModelUsage


class StubLiveAI:
    """Deterministic provider double at the BYOK boundary; no network calls."""

    def complete_json(self, _config, *, system: str, user: str, max_tokens: int):
        del user, max_tokens
        usage = ModelUsage(input_tokens=21, output_tokens=13)
        if "mailbox intelligence" in system:
            return (
                {
                    "messages": [
                        {
                            "id": "email-alpha-review",
                            "summary": "Jordan needs Atlax Tech to schedule the Project Alpha review.",
                            "summary_points": ["Reply with a time", "Book 30 minutes"],
                            "labels": ["important"],
                            "action_items": [
                                {"title": "Schedule the Project Alpha review", "due_at": None}
                            ],
                        }
                    ]
                },
                usage,
            )
        if "email writing assistant" in system:
            return (
                {
                    "subject": "Re: Project Alpha review meeting next week",
                    "body": "Hi Jordan,\n\nThursday at 10:00 works for me.\n\nBest,\nAtlax Tech",
                    "replacement": "Thursday at 10:00 works for me.",
                },
                usage,
            )
        if "workflow planner" in system:
            return (
                {
                    "summary": "Archive the selected newsletter after review.",
                    "actions": [
                        {
                            "type": "archive",
                            "message_ids": ["email-newsletter"],
                            "label_id": None,
                            "until": None,
                        }
                    ],
                },
                usage,
            )
        if "grounded message assistant" in system:
            return (
                {
                    "answer": "Jordan is waiting for Atlax Tech to confirm a review time.",
                    "source_ids": ["email:email-alpha-review"],
                },
                usage,
            )
        return ({"status": "ok"}, usage)

    def test_connection(self, config):
        return {
            "status": "connected",
            "model": config["model"],
            "usage": {"input_tokens": 2, "output_tokens": 1},
        }


def _demo(tmp_path):
    application = create_app(tmp_path / "runtime")
    application.state.container.mailbox._ai = StubLiveAI()
    return application


def _connect_deepseek(client: TestClient) -> dict:
    response = client.put(
        "/api/mailbox/settings/provider",
        json={
            "provider": "deepseek",
            "base_url": "https://api.deepseek.com",
            "model": "deepseek-v4-flash",
            "api_key": "sk-demo-secret-value",
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["provider"]


def _generate_reply(client: TestClient) -> dict:
    response = client.post(
        "/api/mailbox/compose/generate",
        json={
            "email_id": "email-alpha-review",
            "mode": "reply",
            "intent": "Confirm Thursday at 10:00.",
            "style": "professional",
            "language": "English",
            "operation": "generate",
            "attachments": ["agenda.pdf"],
        },
    )
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_mailbox_snapshot_is_a_real_mutable_product_projection(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        response = client.get("/api/mailbox")
        mailbox = response.json()["mailbox"]

        assert response.status_code == 200
        assert mailbox["account"] == {
            "name": "Atlax Tech",
            "email": "team@atlax-tech.example",
            "plan": "Local demo",
        }
        assert len(mailbox["messages"]) == 24
        assert {account["provider"] for account in mailbox["accounts"]} == {
            "Gmail", "Outlook", "iCloud", "QQ Mail"
        }
        assert sum(account["count"] for account in mailbox["accounts"]) == 24
        assert {label["label_id"] for label in mailbox["smart_labels"]} == {
            "important",
            "promotion",
            "notification",
        }
        assert len(mailbox["tasks"]) == 3
        assert mailbox["knowledge"]["mail_items"] == 24

        updated = client.patch(
            "/api/mailbox/messages/email-alpha-review",
            json={"unread": False, "starred": True},
        )
        assert updated.status_code == 200
        assert updated.json()["state"]["unread"] is False
        assert updated.json()["state"]["starred"] is True


def test_smart_label_contract_keeps_defaults_and_caps_custom_labels(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        rename_default = client.patch(
            "/api/mailbox/labels/important", json={"name": "VIP"}
        )
        delete_default = client.delete("/api/mailbox/labels/important")
        prompt_update = client.patch(
            "/api/mailbox/labels/important",
            json={"prompt": "Messages requiring my decision or a deadline"},
        )

        assert rename_default.status_code == 422
        assert delete_default.status_code == 422
        assert prompt_update.status_code == 200
        assert prompt_update.json()["label"]["name"] == "Important"

        for name in ("Work", "OTP", "Billing"):
            created = client.post(
                "/api/mailbox/labels",
                json={
                    "name": name,
                    "prompt": f"Messages related to {name} workflows",
                    "color": "#878a8c",
                    "apply_recent": True,
                },
            )
            assert created.status_code == 201, created.text

        overflow = client.post(
            "/api/mailbox/labels",
            json={"name": "Travel", "prompt": "Travel booking messages"},
        )
        assert overflow.status_code == 422


def test_mock_account_can_be_added_and_selected_by_the_client_projection(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        created = client.post(
            "/api/mailbox/accounts",
            json={
                "provider": "Yahoo",
                "display_name": "Atlax Tech · Yahoo",
                "email": "labs@atlax-tech.example",
            },
        )
        mailbox = client.get("/api/mailbox").json()["mailbox"]

        assert created.status_code == 201, created.text
        assert created.json()["account"]["provider"] == "Yahoo"
        added = next(
            account for account in mailbox["accounts"] if account["provider"] == "Yahoo"
        )
        assert added["email"] == "labs@atlax-tech.example"
        assert added["count"] == 0

        duplicate = client.post(
            "/api/mailbox/accounts",
            json={
                "provider": "Yahoo",
                "display_name": "Duplicate",
                "email": "labs@atlax-tech.example",
            },
        )
        assert duplicate.status_code == 422


def test_fixture_growth_is_classified_without_restoring_user_removed_labels(tmp_path):
    runtime = tmp_path / "runtime"
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        removed = client.post(
            "/api/mailbox/messages/email-github-security/labels",
            json={"label_id": "notification", "applied": False},
        )
        assert removed.status_code == 200

    repository = application.state.container.mailbox._repo
    with repository._conn:
        repository._conn.execute(
            "DELETE FROM message_labels WHERE message_id = ?",
            ("email-product-launch-news",),
        )
        repository._conn.execute(
            "DELETE FROM mailbox_message_state WHERE message_id = ?",
            ("email-product-launch-news",),
        )

    restarted = create_app(runtime)
    with TestClient(restarted, raise_server_exceptions=False) as client:
        messages = client.get("/api/mailbox").json()["mailbox"]["messages"]
        manual = next(item for item in messages if item["id"] == "email-github-security")
        newly_inserted = next(
            item for item in messages if item["id"] == "email-product-launch-news"
        )

        assert not any(label["label_id"] == "notification" for label in manual["labels"])
        assert any(label["label_id"] == "promotion" for label in newly_inserted["labels"])


def test_byok_is_live_capable_and_never_returns_the_secret(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        public = _connect_deepseek(client)
        fetched = client.get("/api/mailbox/settings/provider")
        tested = client.post("/api/mailbox/settings/provider/test")
        health = client.get("/health")

        assert public["configured"] is True
        assert public["key_hint"] == "••••alue"
        assert "api_key" not in public
        assert "sk-demo-secret-value" not in fetched.text
        assert tested.json()["result"]["status"] == "connected"
        assert health.json()["mode"] == "live-byok"
        assert health.json()["model"] == "deepseek-v4-flash"


def test_live_ai_refresh_persists_summary_label_and_task(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        _connect_deepseek(client)
        refreshed = client.post("/api/mailbox/ai/refresh")
        mailbox = client.get("/api/mailbox").json()["mailbox"]
        message = next(
            item for item in mailbox["messages"] if item["id"] == "email-alpha-review"
        )

        assert refreshed.status_code == 200, refreshed.text
        assert refreshed.json()["result"]["processed"] == 1
        assert message["summary"].startswith("Jordan needs Atlax Tech")
        assert message["summary_points"] == ["Reply with a time", "Book 30 minutes"]
        assert any(label["source"] == "ai:deepseek-v4-flash" for label in message["labels"])
        assert any(task["source"] == "thread-agent" for task in message["tasks"])


def test_generated_reply_requires_exact_review_and_is_idempotent(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        _connect_deepseek(client)
        result = _generate_reply(client)
        draft = result["draft"]

        assert result["ai"]["attachments_ignored"] is True
        assert result["ai"]["ignored_attachment_names"] == ["agenda.pdf"]
        assert draft["status"] == "editing"

        saved = client.put(
            f"/api/mailbox/drafts/{draft['draft_id']}",
            json={
                "to": draft["to"],
                "cc": [],
                "bcc": [],
                "subject": result["subject"],
                "body": result["body"],
                "attachments": ["agenda.pdf"],
            },
        )
        assert saved.status_code == 200, saved.text
        reviewed = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/review"
        ).json()["draft"]
        assert reviewed["status"] == "awaiting_approval"

        wrong = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/decision",
            json={"payload_hash": "0" * 64, "decision": "approve"},
        )
        first = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/decision",
            json={"payload_hash": reviewed["payload_hash"], "decision": "approve"},
        )
        duplicate = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/decision",
            json={"payload_hash": reviewed["payload_hash"], "decision": "approve"},
        )

        assert wrong.status_code == 422
        assert first.json()["draft"]["status"] == "sent"
        assert duplicate.json()["draft"]["receipt"] == first.json()["draft"]["receipt"]


def test_traditional_draft_can_be_reviewed_without_ai(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        created = client.post(
            "/api/mailbox/drafts",
            json={
                "email_id": None,
                "mode": "compose",
                "to": ["partner@example.com"],
                "cc": [],
                "bcc": [],
                "subject": "Project update",
                "body": "Hi,\n\nThe milestone is on track.\n\nBest,\nAtlax Tech",
                "attachments": ["milestone.pdf"],
                "style": "professional",
                "language": "English",
                "scheduled_for": None,
            },
        )
        assert created.status_code == 201, created.text
        draft = created.json()["draft"]
        assert draft["status"] == "editing"

        reviewed = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/review"
        )
        assert reviewed.status_code == 200
        assert reviewed.json()["draft"]["status"] == "awaiting_approval"

        # Traditional draft creation never invokes the provider and works
        # before a DeepSeek key is configured.
        assert client.get("/health").json()["mode"] == "offline-baseline"


def test_task_user_override_beats_agent_status_updates(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        _connect_deepseek(client)
        manual = client.patch(
            "/api/mailbox/tasks/task-alpha-review", json={"status": "done"}
        )
        result = _generate_reply(client)
        draft = result["draft"]
        client.put(
            f"/api/mailbox/drafts/{draft['draft_id']}",
            json={
                "to": draft["to"], "cc": [], "bcc": [],
                "subject": result["subject"], "body": result["body"],
                "attachments": [],
            },
        )
        reviewed = client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/review"
        ).json()["draft"]
        client.post(
            f"/api/mailbox/drafts/{draft['draft_id']}/decision",
            json={"payload_hash": reviewed["payload_hash"], "decision": "approve"},
        )
        tasks = client.get("/api/mailbox").json()["mailbox"]["tasks"]
        task = next(item for item in tasks if item["task_id"] == "task-alpha-review")

        assert manual.json()["task"]["user_override"] is True
        assert task["status"] == "done"
        assert task["user_override"] is True


def test_reminders_support_create_rich_edit_and_delete(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        created = client.post(
            "/api/mailbox/tasks",
            json={
                "title": "Prepare the launch checklist",
                "due_at": "2026-08-13T09:00:00Z",
                "priority": "high",
                "flagged": True,
                "notes": "Link the source decisions before the review.",
                "list_name": "Launch",
            },
        )
        assert created.status_code == 201, created.text
        task = created.json()["task"]
        assert task["priority"] == "high"
        assert task["flagged"] is True

        updated = client.patch(
            f"/api/mailbox/tasks/{task['task_id']}",
            json={
                "title": "Prepare and share the launch checklist",
                "status": "scheduled",
                "priority": "medium",
                "notes": "Decision links verified.",
                "flagged": False,
            },
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["task"]["status"] == "scheduled"
        assert updated.json()["task"]["user_override"] is True

        deleted = client.delete(f"/api/mailbox/tasks/{task['task_id']}")
        assert deleted.status_code == 204
        ids = {
            item["task_id"]
            for item in client.get("/api/mailbox").json()["mailbox"]["tasks"]
        }
        assert task["task_id"] not in ids


def test_message_ai_is_grounded_and_excludes_attachments(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        _connect_deepseek(client)
        response = client.post(
            "/api/mailbox/messages/email-alpha-review/ask",
            json={"question": "What is Jordan waiting for?"},
        )

        assert response.status_code == 200, response.text
        result = response.json()["result"]
        assert result["answer"].startswith("Jordan is waiting")
        assert result["attachments_ignored"] is True
        assert result["model"] == "deepseek-v4-flash"


def test_assistant_plan_is_allowlisted_approved_and_idempotent(tmp_path):
    application = _demo(tmp_path)
    with TestClient(application, raise_server_exceptions=False) as client:
        _connect_deepseek(client)
        proposed = client.post(
            "/api/mailbox/assistant/plans",
            json={"command": "Archive the newsletter"},
        )
        plan = proposed.json()["plan"]
        wrong = client.post(
            f"/api/mailbox/assistant/plans/{plan['plan_id']}/execute",
            json={"plan_hash": "f" * 64},
        )
        first = client.post(
            f"/api/mailbox/assistant/plans/{plan['plan_id']}/execute",
            json={"plan_hash": plan["plan_hash"]},
        )
        second = client.post(
            f"/api/mailbox/assistant/plans/{plan['plan_id']}/execute",
            json={"plan_hash": plan["plan_hash"]},
        )
        mailbox = client.get("/api/mailbox").json()["mailbox"]
        newsletter = next(
            item for item in mailbox["messages"] if item["id"] == "email-newsletter"
        )

        assert proposed.status_code == 201, proposed.text
        assert plan["actions"] == [
            {
                "type": "archive",
                "message_ids": ["email-newsletter"],
                "label_id": None,
                "until": None,
            }
        ]
        assert wrong.status_code == 422
        assert first.json()["plan"]["status"] == "completed"
        assert second.json()["plan"] == first.json()["plan"]
        assert newsletter["state"]["archived"] is True
