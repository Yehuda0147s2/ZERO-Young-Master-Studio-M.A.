"""Resource-aware and dependency-aware task scheduler."""

from __future__ import annotations

from pathlib import Path

from core.config import ZeroConfig, read_system_resources
from core.task_manager import TaskManager, TaskRecord, TaskStatus


class TaskScheduler:
    """Selects runnable tasks respecting dependency DAGs and memory constraints."""

    def __init__(self, task_manager: TaskManager, config: ZeroConfig) -> None:
        self.task_manager = task_manager
        self.config = config

    def max_concurrency_allowed(self, root_dir: Path) -> int:
        resources = read_system_resources(root_dir)
        ram_available = resources.get("ram_available_mb")
        if isinstance(ram_available, int) and ram_available < 1536:
            return 1
        return max(1, self.config.max_concurrent_agents)

    def next_runnable_tasks(self, project_id: str) -> list[TaskRecord]:
        """Return tasks whose dependencies are COMPLETED and status is PENDING/ASSIGNED/WAITING."""
        tasks = self.task_manager.list_tasks(project_id=project_id)
        candidates: list[TaskRecord] = []
        for task in tasks:
            if task.status not in {TaskStatus.PENDING, TaskStatus.ASSIGNED, TaskStatus.WAITING}:
                continue
            if self.task_manager.dependencies_satisfied(task):
                candidates.append(task)
        candidates.sort(key=lambda t: (t.priority, t.created_at))
        limit = self.max_concurrency_allowed(self.config.root_dir)
        return candidates[:limit]
