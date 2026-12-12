"""Persistent task lifecycle manager with strict state machine and output validation."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any

from core.permissions import resolve_confined_path, validate_identifier
from memory.database import Database, utc_now_iso


class TaskStatus(str, Enum):
    PENDING = "PENDING"
    PLANNING = "PLANNING"
    ASSIGNED = "ASSIGNED"
    RUNNING = "RUNNING"
    WAITING = "WAITING"
    REVIEW = "REVIEW"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


VALID_TRANSITIONS: dict[TaskStatus, frozenset[TaskStatus]] = {
    TaskStatus.PENDING: frozenset(
        {TaskStatus.PLANNING, TaskStatus.ASSIGNED, TaskStatus.WAITING, TaskStatus.CANCELLED}
    ),
    TaskStatus.PLANNING: frozenset(
        {TaskStatus.ASSIGNED, TaskStatus.WAITING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.ASSIGNED: frozenset(
        {TaskStatus.RUNNING, TaskStatus.WAITING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.RUNNING: frozenset(
        {TaskStatus.REVIEW, TaskStatus.WAITING, TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.WAITING: frozenset(
        {TaskStatus.ASSIGNED, TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED}
    ),
    TaskStatus.REVIEW: frozenset(
        {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.RUNNING, TaskStatus.CANCELLED}
    ),
    TaskStatus.COMPLETED: frozenset(),
    TaskStatus.FAILED: frozenset({TaskStatus.PENDING, TaskStatus.ASSIGNED, TaskStatus.RUNNING}),
    TaskStatus.CANCELLED: frozenset(),
}


class TaskValidationError(ValueError):
    """Raised when a task transition or deliverable check fails."""


@dataclass
class TaskRecord:
    task_id: str
    project_id: str
    assigned_agent: str
    description: str
    priority: int
    dependencies: list[str]
    input_files: list[str]
    output_files: list[str]
    status: TaskStatus
    created_at: str
    updated_at: str
    completed_at: str | None
    error_info: str | None
    retry_count: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "task_id": self.task_id,
            "project_id": self.project_id,
            "assigned_agent": self.assigned_agent,
            "description": self.description,
            "priority": self.priority,
            "dependencies": self.dependencies,
            "input_files": self.input_files,
            "output_files": self.output_files,
            "status": self.status.value,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "completed_at": self.completed_at,
            "error_info": self.error_info,
            "retry_count": self.retry_count,
        }


class TaskManager:
    """Manages task creation, dependency resolution, transitions, and output verification."""

    def __init__(self, db: Database, root_dir: Path) -> None:
        self.db = db
        self.root_dir = root_dir.resolve()

    def create_task(
        self,
        project_id: str,
        assigned_agent: str,
        description: str,
        priority: int = 5,
        dependencies: list[str] | None = None,
        input_files: list[str] | None = None,
        output_files: list[str] | None = None,
        initial_status: TaskStatus = TaskStatus.PENDING,
        task_id: str | None = None,
    ) -> TaskRecord:
        validate_identifier(project_id, "project_id")
        validate_identifier(assigned_agent, "assigned_agent")
        tid = task_id or f"TSK-{uuid.uuid4().hex[:8].upper()}"
        validate_identifier(tid, "task_id")

        now = utc_now_iso()
        deps = list(dependencies or [])
        inputs = list(input_files or [])
        outputs = list(output_files or [])
        bounded_priority = max(1, min(10, int(priority)))

        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO tasks (
                    task_id, project_id, assigned_agent, description, priority,
                    dependencies_json, input_files_json, output_files_json,
                    status, created_at, updated_at, completed_at, error_info, retry_count
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, 0)
                """,
                (
                    tid,
                    project_id,
                    assigned_agent,
                    description.strip(),
                    bounded_priority,
                    self.db.dumps(deps),
                    self.db.dumps(inputs),
                    self.db.dumps(outputs),
                    initial_status.value,
                    now,
                    now,
                ),
            )
        return self.get_task(tid)

    def get_task(self, task_id: str) -> TaskRecord:
        with self.db.connect() as conn:
            row = conn.execute("SELECT * FROM tasks WHERE task_id = ?", (task_id,)).fetchone()
        if row is None:
            raise KeyError(f"Task not found: {task_id}")
        return self._row_to_record(row)

    def list_tasks(
        self,
        project_id: str | None = None,
        agent_id: str | None = None,
        status: TaskStatus | None = None,
    ) -> list[TaskRecord]:
        clauses: list[str] = []
        params: list[Any] = []
        if project_id:
            clauses.append("project_id = ?")
            params.append(project_id)
        if agent_id:
            clauses.append("assigned_agent = ?")
            params.append(agent_id)
        if status:
            clauses.append("status = ?")
            params.append(status.value)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with self.db.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM tasks {where_sql} ORDER BY priority ASC, created_at ASC",
                params,
            ).fetchall()
        return [self._row_to_record(r) for r in rows]

    def transition(
        self,
        task_id: str,
        next_status: TaskStatus,
        output_files: list[str] | None = None,
        error_info: str | None = None,
        increment_retry: bool = False,
    ) -> TaskRecord:
        current = self.get_task(task_id)
        if next_status == current.status:
            return current

        allowed = VALID_TRANSITIONS.get(current.status, frozenset())
        if next_status not in allowed:
            raise TaskValidationError(
                f"Illegal task state transition for {task_id}: {current.status.value} -> {next_status.value}"
            )

        final_outputs = list(output_files) if output_files is not None else list(current.output_files)

        if next_status == TaskStatus.COMPLETED:
            self.verify_outputs_exist(final_outputs, task_id=task_id)

        now = utc_now_iso()
        completed_at = now if next_status == TaskStatus.COMPLETED else current.completed_at
        retry_count = current.retry_count + (1 if increment_retry else 0)

        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE tasks
                SET status = ?, output_files_json = ?, updated_at = ?, completed_at = ?,
                    error_info = ?, retry_count = ?
                WHERE task_id = ?
                """,
                (
                    next_status.value,
                    self.db.dumps(final_outputs),
                    now,
                    completed_at,
                    error_info,
                    retry_count,
                    task_id,
                ),
            )
        return self.get_task(task_id)

    def verify_outputs_exist(self, output_files: list[str], task_id: str = "") -> None:
        """Enforce rule: a task cannot complete unless real, non-empty output artifacts exist."""
        if not output_files:
            raise TaskValidationError(
                f"Task {task_id} cannot be marked COMPLETED without declared output_files."
            )
        for rel_path in output_files:
            resolved = resolve_confined_path(self.root_dir, rel_path)
            if not resolved.is_file() or resolved.stat().st_size == 0:
                raise TaskValidationError(
                    f"Task {task_id} output artifact missing or empty: {rel_path}"
                )

    def dependencies_satisfied(self, task: TaskRecord) -> bool:
        if not task.dependencies:
            return True
        with self.db.connect() as conn:
            placeholders = ",".join("?" for _ in task.dependencies)
            rows = conn.execute(
                f"SELECT task_id, status FROM tasks WHERE task_id IN ({placeholders})",
                task.dependencies,
            ).fetchall()
        status_map = {row["task_id"]: row["status"] for row in rows}
        return all(status_map.get(dep_id) == TaskStatus.COMPLETED.value for dep_id in task.dependencies)

    def _row_to_record(self, row: Any) -> TaskRecord:
        return TaskRecord(
            task_id=row["task_id"],
            project_id=row["project_id"],
            assigned_agent=row["assigned_agent"],
            description=row["description"],
            priority=int(row["priority"]),
            dependencies=self.db.loads(row["dependencies_json"], []),
            input_files=self.db.loads(row["input_files_json"], []),
            output_files=self.db.loads(row["output_files_json"], []),
            status=TaskStatus(row["status"]),
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            completed_at=row["completed_at"],
            error_info=row["error_info"],
            retry_count=int(row["retry_count"]),
        )
