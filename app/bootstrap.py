"""Dependency composition for the offline ActMail demo."""
from __future__ import annotations

import os
import sqlite3
from pathlib import Path

from langgraph.checkpoint.sqlite import SqliteSaver

from app.application.mailbox import MailboxService
from app.application.service import ActMailService
from app.model.byok import ByokAIProvider, ConfiguredModelProvider
from app.model.gateway import ModelGateway
from app.persistence.approval import ApprovalRepository
from app.persistence.execution import SqliteExecutionJournal, SqliteMockToolStore
from app.persistence.fixtures import FixtureEmailRepository
from app.persistence.mailbox import MailboxRepository
from app.persistence.runs import RunRepository
from app.retrieval.embeddings import FakeEmbedding
from app.retrieval.knowledge import KnowledgeStore
from app.retrieval.memory import SqliteMemoryStore
from app.tools.registry import ToolRegistry
from app.tools.reliability import FailureInjector
from app.workflow.graph import build_graph
from app.workflow.permission import PermissionPolicy
from app.workflow.serialization import checkpoint_serializer


DEFAULT_USER_ID = "demo-user"
DEFAULT_MEMORIES = (
    "Default meeting duration is 30 minutes.",
    "Working hours are 09:00–17:00 in Asia/Shanghai.",
)


class AppContainer:
    def __init__(
        self,
        data_dir: str | Path | None = None,
        *,
        failure_injector: FailureInjector | None = None,
    ) -> None:
        default_dir = Path(__file__).resolve().parents[1] / "data" / ".runtime"
        self.data_dir = Path(
            data_dir or os.getenv("ACTMAIL_DATA_DIR", str(default_dir))
        )
        self.data_dir.mkdir(parents=True, exist_ok=True)

        business_db = self.data_dir / "business.sqlite"
        tools_db = self.data_dir / "tools.sqlite"
        checkpoint_db = self.data_dir / "checkpoints.sqlite"

        self.emails = FixtureEmailRepository()
        self.runs = RunRepository(business_db)
        self.approvals = ApprovalRepository(business_db)
        self.memories = SqliteMemoryStore(business_db)
        self.mailbox_repository = MailboxRepository(business_db)
        self.execution_journal = SqliteExecutionJournal(tools_db)
        self.tool_store = SqliteMockToolStore(tools_db)
        self.failure_injector = failure_injector or FailureInjector()
        self.registry = ToolRegistry(
            self.tool_store,
            journal=self.execution_journal,
            failure_injector=self.failure_injector,
            max_attempts=2,
        )

        self.knowledge = KnowledgeStore(
            FakeEmbedding(),
            db_uri=str(self.data_dir / "lancedb"),
            table_name="actmail_knowledge",
        )
        self.knowledge.ingest_dir()
        self.gateway = ModelGateway(
            ConfiguredModelProvider(self.mailbox_repository)
        )

        self._checkpoint_conn = sqlite3.connect(
            checkpoint_db,
            check_same_thread=False,
        )
        self.graph = build_graph(
            email_loader=self.emails.get,
            gateway=self.gateway,
            knowledge_store=self.knowledge,
            memory_store=self.memories,
            registry=self.registry,
            permission_policy=PermissionPolicy(self.registry),
            approval_repository=self.approvals,
            checkpointer=SqliteSaver(
                self._checkpoint_conn,
                serde=checkpoint_serializer(),
            ),
        )
        self._seed_demo_memories()
        self.service = ActMailService(
            email_repository=self.emails,
            run_repository=self.runs,
            memory_store=self.memories,
            graph=self.graph,
            registry=self.registry,
            approval_repository=self.approvals,
        )
        self.mailbox = MailboxService(
            repository=self.mailbox_repository,
            email_repository=self.emails,
            work_service=self.service,
            knowledge_store=self.knowledge,
            memory_store=self.memories,
            tool_store=self.tool_store,
            ai_provider=ByokAIProvider(),
        )

    def reset_demo(self) -> None:
        self.runs.reset()
        self.approvals.reset()
        self.memories.reset()
        self.execution_journal.reset()
        self.tool_store.reset()
        self.failure_injector.clear()
        self._reset_checkpoints()
        self._seed_demo_memories()
        self.mailbox.reset()

    def _seed_demo_memories(self) -> None:
        for content in DEFAULT_MEMORIES:
            self.memories.persist(DEFAULT_USER_ID, content)

    def _reset_checkpoints(self) -> None:
        tables = {
            row[0]
            for row in self._checkpoint_conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        allowed = {
            "checkpoints",
            "writes",
            "checkpoint_writes",
            "checkpoint_blobs",
        }
        with self._checkpoint_conn:
            for table in sorted(tables & allowed):
                # Table names come from a fixed allowlist, not user input.
                self._checkpoint_conn.execute(f'DELETE FROM "{table}"')
