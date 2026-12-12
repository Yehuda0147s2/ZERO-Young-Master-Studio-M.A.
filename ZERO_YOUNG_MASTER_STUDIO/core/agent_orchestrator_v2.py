"""ZeroAgentOrchestrator — ZERO 2.0 dependency-aware, schema-checked, profile-adaptive coordinator."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass
import time
from typing import Any, Callable

from agents.specialists import SpecialistAgentSpec, SpecialistRegistry
from communication.message_bus import EchoMessageBus
from communication.message_models import MessageType
from core.config import ZeroConfig
from core.permissions import SecurityViolationError
from core.resource_manager import ResourceManager
from memory.database import Database, utc_now_iso
from memory.project_memory import ProjectMemoryStore


@dataclass
class AgentStepSpec:
    step_id: str
    agent_id: str
    depends_on: tuple[str, ...]
    payload: dict[str, Any]
    required_permission: str
    handler: Callable[[dict[str, Any]], dict[str, Any]]


class ZeroAgentOrchestrator:
    """Executes structured multi-agent workflows with schema checks, permissions, metrics, and device-profile pacing."""

    def __init__(
        self,
        *,
        config: ZeroConfig,
        db: Database,
        echo: EchoMessageBus,
        project_memory: ProjectMemoryStore,
        resources: ResourceManager,
        specialists: SpecialistRegistry,
    ) -> None:
        self.config = config
        self.db = db
        self.echo = echo
        self.project_memory = project_memory
        self.resources = resources
        self.specialists = specialists

    def workforce_summary(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            core_rows = conn.execute("SELECT agent_id, name, role, behavior_state, health_status FROM agents ORDER BY rowid ASC").fetchall()
        spec_rows = self.specialists.list_records()
        snap = self.resources.snapshot()
        return {
            "core_agents": [dict(r) for r in core_rows],
            "specialist_agents": spec_rows,
            "core_count": len(core_rows),
            "specialist_count": len(spec_rows),
            "total_workforce": len(core_rows) + len(spec_rows),
            "device_profile": snap.get("device_profile", self.config.device_profile),
            "safe_concurrent_workers": snap.get("safe_concurrent_workers", 1),
        }

    def validate_step_contracts(
        self,
        agent: SpecialistAgentSpec,
        payload: dict[str, Any],
        required_permission: str,
    ) -> None:
        if required_permission not in set(agent.permissions):
            raise SecurityViolationError(
                f"Specialist {agent.agent_id} lacks required permission '{required_permission}'."
            )
        missing_keys = [k for k in agent.input_schema if k not in payload]
        if missing_keys:
            raise ValueError(
                f"Specialist {agent.agent_id} input contract missing keys: {', '.join(missing_keys)}"
            )

    def execute_dag(
        self,
        *,
        project_id: str,
        steps: list[AgentStepSpec],
        correlation_id: str,
    ) -> dict[str, Any]:
        """Run a DAG of specialist agent steps, respecting MOBILE sequential vs DESKTOP parallel policies."""
        snap = self.resources.snapshot()
        profile = str(snap.get("device_profile", self.config.device_profile))
        # On MOBILE or low-memory devices force strict single-worker sequential execution.
        max_workers = 1 if profile == "MOBILE" else max(1, min(3, int(snap.get("safe_concurrent_workers", 2))))

        pending = {s.step_id: s for s in steps}
        completed: dict[str, dict[str, Any]] = {}
        trace: list[dict[str, Any]] = []

        while pending:
            ready = [
                step
                for step in pending.values()
                if all(dep in completed for dep in step.depends_on)
            ]
            if not ready:
                raise RuntimeError("Cyclic or unsatisfied dependency in specialist DAG.")

            if max_workers == 1 or len(ready) == 1:
                for step in ready:
                    res = self._run_single_step(step, project_id=project_id, correlation_id=correlation_id, upstream=completed)
                    completed[step.step_id] = res["output"]
                    trace.append(res)
                    del pending[step.step_id]
            else:
                with ThreadPoolExecutor(max_workers=min(max_workers, len(ready))) as pool:
                    fut_map = {
                        pool.submit(
                            self._run_single_step,
                            step,
                            project_id=project_id,
                            correlation_id=correlation_id,
                            upstream=dict(completed),
                        ): step
                        for step in ready
                    }
                    for fut in as_completed(fut_map):
                        step = fut_map[fut]
                        res = fut.result()
                        completed[step.step_id] = res["output"]
                        trace.append(res)
                        del pending[step.step_id]

        return {
            "ok": True,
            "project_id": project_id,
            "correlation_id": correlation_id,
            "device_profile": profile,
            "concurrency_workers": max_workers,
            "steps_executed": len(trace),
            "trace": trace,
            "outputs": completed,
        }

    def _run_single_step(
        self,
        step: AgentStepSpec,
        *,
        project_id: str,
        correlation_id: str,
        upstream: dict[str, dict[str, Any]],
    ) -> dict[str, Any]:
        spec = self.specialists.get(step.agent_id)
        t0 = time.monotonic()
        enriched_payload = dict(step.payload)
        enriched_payload["_upstream"] = {dep: upstream[dep] for dep in step.depends_on if dep in upstream}

        self.validate_step_contracts(spec, enriched_payload, step.required_permission)
        self.echo.send(
            sender="ZERO",
            receiver=spec.parent_agent_id,
            project_id=project_id,
            message_type=MessageType.AGENT_REQUEST,
            content=f"[{correlation_id}] Dispatch specialist {spec.agent_id} ({step.step_id})",
            idempotency_key=f"v2req:{correlation_id}:{step.step_id}",
            correlation_id=correlation_id,
        )

        last_exc: Exception | None = None
        for attempt in range(spec.max_retries + 1):
            try:
                out = step.handler(enriched_payload)
                duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
                self.specialists.record_execution_metric(
                    spec.agent_id,
                    ok=True,
                    duration_ms=duration_ms,
                    behavior_state="IDLE",
                )
                self.project_memory.set(
                    project_id,
                    f"v2_step_{step.step_id}",
                    {
                        "agent_id": spec.agent_id,
                        "parent_agent_id": spec.parent_agent_id,
                        "completed_at": utc_now_iso(),
                        "duration_ms": duration_ms,
                        "output": out,
                    },
                )
                return {
                    "step_id": step.step_id,
                    "agent_id": spec.agent_id,
                    "parent_agent_id": spec.parent_agent_id,
                    "attempt": attempt + 1,
                    "duration_ms": duration_ms,
                    "ok": True,
                    "output": out,
                }
            except Exception as exc:
                last_exc = exc

        duration_ms = round((time.monotonic() - t0) * 1000.0, 2)
        self.specialists.record_execution_metric(
            spec.agent_id,
            ok=False,
            duration_ms=duration_ms,
            error=str(last_exc),
            behavior_state="ERROR",
        )
        self.echo.notify_failure(
            sender=spec.parent_agent_id,
            project_id=project_id,
            error_summary=f"Specialist {spec.agent_id} failed on {step.step_id}: {last_exc}",
            correlation_id=correlation_id,
        )
        raise RuntimeError(f"Specialist {spec.agent_id} exhausted retries on {step.step_id}: {last_exc}")
