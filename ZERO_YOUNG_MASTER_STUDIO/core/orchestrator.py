"""ZERO Core Orchestrator — central director coordinating projects, tasks, and agents."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import uuid
from typing import Any

from agents.base_agent import AgentContext, BehaviorState
from agents.registry import AgentRegistry
from agents.specialists import SpecialistRegistry
from audio.music_studio import MusicAudioStudio
from character.intelligence import CharacterIntelligenceController
from communication.message_bus import EchoMessageBus
from core.agent_orchestrator_v2 import ZeroAgentOrchestrator
from core.config import ZeroConfig
from core.event_bus import EventBus
from core.permissions import resolve_confined_path, sanitize_text_input
from core.project_manager import ProjectManager, ProjectRecord
from core.scheduler import TaskScheduler
from core.task_manager import TaskManager, TaskRecord, TaskStatus, TaskValidationError
from core.tool_registry import PermissionLevel, ToolDefinition, ToolRegistry, register_builtin_tools
from director.production_director import ZeroProductionDirector
from factory.shorts_autopilot import ShortsAutopilot
from integrations.llm.model_manager import ModelManager
from integrations.providers.ecosystem_registry import ZeroProviderRegistry
from integrations.providers.manager import ProviderManager
from learning.course_engine import EducationalCourseEngine
from memory.agent_memory import AgentMemoryStore
from memory.database import Database, utc_now_iso
from memory.memory_manager import MemoryManager
from memory.project_memory import ProjectMemoryStore
from quality.quality_center import ZeroQualityCenter
from world.architecture_studio import ArchitectureStudioPro
from world.templates import WorldTemplateBuilder


@dataclass
class PipelineStage:
    agent_id: str
    description_template: str
    priority: int
    depends_on_previous: bool = True


DEFAULT_PRODUCTION_PIPELINE: tuple[PipelineStage, ...] = (
    PipelineStage("ZERO", "Plan production workflow and quality gates for: {objective}", 1, False),
    PipelineStage("NOVA", "Research topic and verify source references for: {objective}", 2, True),
    PipelineStage("PIXEL", "Define visual identity and thumbnail draft for: {objective}", 3, True),
    PipelineStage("ATLAS", "Design 3D virtual stage and Young Master scene blueprint for: {objective}", 4, True),
    PipelineStage("MOTION", "Create character animation and camera timeline for: {objective}", 5, True),
    PipelineStage("VOX", "Author multilingual narration script and RTL SRT subtitles for: {objective}", 6, True),
    PipelineStage("EDITOR", "Assemble multi-aspect edit manifest for: {objective}", 7, True),
    PipelineStage("SENTINEL", "Inspect generated artifacts and validate deliverables for: {objective}", 8, True),
    PipelineStage("PUBLISHER", "Prepare local distribution package (pending approval) for: {objective}", 9, True),
)


class ZeroOrchestrator:
    """Central intelligence orchestrating projects, dependency DAGs, retries, local AI, and ECHO collaboration."""

    def __init__(self, config: ZeroConfig) -> None:
        self.config = config
        self.db = Database(config.db_path)
        self.event_bus = EventBus()
        self.echo = EchoMessageBus(self.db, self.event_bus)
        self.agent_memory = AgentMemoryStore(self.db)
        self.project_memory = ProjectMemoryStore(self.db)
        self.memory = MemoryManager(self.db)
        self.projects = ProjectManager(self.db, config.root_dir, config.projects_dir)
        self.tasks = TaskManager(self.db, config.root_dir)
        self.scheduler = TaskScheduler(self.tasks, config)
        self.agents = AgentRegistry(self.db, self.echo)
        self.specialists = SpecialistRegistry(self.db)
        self.models = ModelManager(config, self.db)
        self.providers = ProviderManager(config, self.db, self.models)
        self.ecosystem_providers = ZeroProviderRegistry(
            config=config,
            db=self.db,
            models=self.models,
            providers=self.providers,
        )
        self.tools = ToolRegistry(self.db, config.root_dir)
        register_builtin_tools(self.tools, config.root_dir, self.memory.search)
        self._register_echo_tool()
        self.agent_orchestrator_v2 = ZeroAgentOrchestrator(
            config=config,
            db=self.db,
            echo=self.echo,
            project_memory=self.project_memory,
            resources=self.models.resources,
            specialists=self.specialists,
        )
        self.character_ctrl = CharacterIntelligenceController()
        self.world_templates = WorldTemplateBuilder(self.db)
        self.architecture_studio = ArchitectureStudioPro()
        self.music_studio = MusicAudioStudio()
        self.shorts_autopilot = ShortsAutopilot()
        self.courses = EducationalCourseEngine(self.db)
        self.quality_center = ZeroQualityCenter(config=config, db=self.db)
        self.director = ZeroProductionDirector(self)

    def _register_echo_tool(self) -> None:
        def _send_echo(args: dict[str, Any]) -> dict[str, Any]:
            from communication.message_models import MessageType

            msg = self.echo.send(
                sender=str(args["sender"]).upper(),
                receiver=str(args["receiver"]).upper(),
                content=str(args["content"]),
                project_id=args.get("project_id"),
                message_type=MessageType(str(args.get("message_type", "AGENT_REQUEST"))),
            )
            return {"message_id": msg.message_id, "status": msg.status}

        self.tools.register(
            ToolDefinition(
                name="echo_send_message",
                description="Send a persistent structured message through the ECHO bus.",
                input_schema={
                    "sender": "string",
                    "receiver": "string",
                    "content": "string",
                    "project_id": "string?",
                    "message_type": "string?",
                },
                output_schema={"message_id": "string", "status": "string"},
                permission_level=PermissionLevel.ORCHESTRATION,
                timeout_seconds=5,
                handler=_send_echo,
            )
        )

    def initialize_studio(self) -> dict[str, Any]:
        """Initialize directories, SQLite schema migrations, and all 10 core + 15 specialist workforce agents."""
        self.config.projects_dir.mkdir(parents=True, exist_ok=True)
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        self.config.logs_dir.mkdir(parents=True, exist_ok=True)
        self.config.models_dir.mkdir(parents=True, exist_ok=True)

        applied_migrations = self.db.initialize()
        agent_count = self.agents.sync_to_database()
        specialist_count = self.specialists.sync_to_database()
        self.db.record_log(
            level="INFO",
            component="ZERO",
            message=(
                f"Studio initialized ({agent_count} core + {specialist_count} specialist agents, "
                f"migrations={applied_migrations or 'up-to-date'})."
            ),
        )
        return {
            "initialized": True,
            "db_path": str(self.config.db_path),
            "applied_migrations": applied_migrations,
            "agents_registered": agent_count,
            "specialists_registered": specialist_count,
            "total_workforce": agent_count + specialist_count,
        }

    def ensure_initialized(self) -> None:
        # Ensure latest migrations (including ZERO 2.0 tables) are applied cleanly on older DBs
        self.db.initialize()
        if self.db.get_counts().get("agents", 0) < 10:
            self.agents.sync_to_database()
        with self.db.connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM specialist_agents").fetchone()
            spec_cnt = int(row["cnt"]) if row else 0
        if spec_cnt < 15:
            self.specialists.sync_to_database()

    def _build_agent_context(self, project_dir: Path | None = None) -> AgentContext:
        return AgentContext(
            root_dir=self.config.root_dir,
            project_dir=(project_dir or self.config.root_dir),
            db=self.db,
            echo=self.echo,
            agent_memory=self.agent_memory,
            project_memory=self.project_memory,
            model_manager=self.models,
            memory_manager=self.memory,
            tool_registry=self.tools,
            provider_manager=self.providers,
        )

    def create_production_project(
        self,
        title: str,
        objective: str | None = None,
        project_id: str | None = None,
    ) -> tuple[ProjectRecord, list[TaskRecord]]:
        """Create a project and decompose its objective into dependency-linked studio tasks."""
        self.ensure_initialized()
        clean_title = sanitize_text_input(title, max_length=200)
        clean_objective = sanitize_text_input(objective or clean_title, max_length=2000)

        project = self.projects.create_project(
            title=clean_title,
            objective=clean_objective,
            metadata={"pipeline_version": "phase3-v0.2.0"},
            project_id=project_id,
        )
        self.project_memory.set(project.project_id, "objective", clean_objective)
        self.project_memory.set(project.project_id, "title", clean_title)

        created_tasks: list[TaskRecord] = []
        prev_task_id: str | None = None
        for stage in DEFAULT_PRODUCTION_PIPELINE:
            deps = [prev_task_id] if (stage.depends_on_previous and prev_task_id) else []
            task = self.tasks.create_task(
                project_id=project.project_id,
                assigned_agent=stage.agent_id,
                description=stage.description_template.format(objective=clean_objective),
                priority=stage.priority,
                dependencies=deps,
                initial_status=TaskStatus.ASSIGNED,
            )
            created_tasks.append(task)
            prev_task_id = task.task_id

        self.projects.update_status(project.project_id, "PLANNED")
        self.echo.broadcast(
            sender="ZERO",
            project_id=project.project_id,
            content=f"New project {project.project_id} planned: '{clean_title}' ({len(created_tasks)} tasks).",
        )
        self.db.record_log(
            level="INFO",
            component="ZERO",
            project_id=project.project_id,
            message=f"Created project {project.project_id} with {len(created_tasks)} tasks.",
        )
        return self.projects.get_project(project.project_id), created_tasks

    def execute_task(self, task_id: str, max_retries: int = 2) -> TaskRecord:
        """Execute a single task through its assigned agent with validation and retry handling."""
        self.ensure_initialized()
        task = self.tasks.get_task(task_id)
        project = self.projects.get_project(task.project_id)
        if not self.tasks.dependencies_satisfied(task):
            raise TaskValidationError(f"Dependencies not yet COMPLETED for task {task_id}.")

        agent = self.agents.get(task.assigned_agent)
        project_dir = resolve_confined_path(self.config.root_dir, project.workspace_path)
        ctx = self._build_agent_context(project_dir)

        self.tasks.transition(task.task_id, TaskStatus.RUNNING)
        agent.set_behavior(self.db, BehaviorState.WORKING, active_task_id=task.task_id, workload_delta=1)
        self.db.record_log(
            level="INFO",
            component=agent.spec.agent_id,
            project_id=task.project_id,
            message=f"Started task {task.task_id}: {task.description}",
        )

        try:
            # Record tool-verified workspace inspection before execution
            agent.invoke_tool(
                "workspace_list_files",
                {"relative_dir": project.workspace_path},
                ctx,
                project_id=task.project_id,
                task_id=task.task_id,
            )
            result = agent.execute(task, ctx)
            if not result.success:
                raise TaskValidationError(result.error or result.summary)

            self.tasks.transition(task.task_id, TaskStatus.REVIEW, output_files=result.output_files)
            completed = self.tasks.transition(
                task.task_id,
                TaskStatus.COMPLETED,
                output_files=result.output_files,
            )
            agent.set_behavior(self.db, BehaviorState.COMPLETED, active_task_id=None, workload_delta=-1)
            agent.set_behavior(self.db, BehaviorState.IDLE, active_task_id=None, workload_delta=0)
            self.db.record_log(
                level="INFO",
                component=agent.spec.agent_id,
                project_id=task.project_id,
                message=f"Completed task {task.task_id}: {result.summary}",
            )
            return completed
        except Exception as exc:
            err_msg = str(exc)
            failed = self.tasks.transition(
                task.task_id,
                TaskStatus.FAILED,
                error_info=err_msg,
                increment_retry=True,
            )
            agent.set_behavior(self.db, BehaviorState.ERROR, active_task_id=task.task_id, workload_delta=-1)
            self.echo.notify_failure(
                sender=agent.spec.agent_id,
                project_id=task.project_id,
                error_summary=f"Task {task.task_id} failed: {err_msg}",
            )
            if failed.retry_count <= max_retries:
                self.db.record_log(
                    level="WARNING",
                    component="ZERO",
                    project_id=task.project_id,
                    message=f"Retrying task {task.task_id} (attempt {failed.retry_count}/{max_retries}).",
                )
                self.tasks.transition(task.task_id, TaskStatus.ASSIGNED, error_info=err_msg)
                return self.execute_task(task.task_id, max_retries=max_retries)
            raise

    def execute_agent_task(self, agent_id: str, task_id: str) -> TaskRecord:
        """Execute a specific task verifying it belongs to the specified agent."""
        self.ensure_initialized()
        agent = self.agents.get(agent_id)
        task = self.tasks.get_task(task_id)
        if task.assigned_agent != agent.spec.agent_id:
            raise TaskValidationError(
                f"Task {task_id} is assigned to {task.assigned_agent}, not {agent.spec.agent_id}."
            )
        return self.execute_task(task_id)

    def agent_think(self, agent_id: str, prompt: str, project_id: str | None = None) -> dict[str, Any]:
        """Invoke an agent's role-specific reasoning with persistent memory and local llama.cpp."""
        self.ensure_initialized()
        agent = self.agents.get(agent_id)
        clean_prompt = sanitize_text_input(prompt, max_length=2000)
        ctx = self._build_agent_context()
        agent.set_behavior(self.db, BehaviorState.WORKING, active_task_id=None, workload_delta=1)
        try:
            result = agent.think(clean_prompt, ctx, project_id=project_id)
            return result
        finally:
            agent.set_behavior(self.db, BehaviorState.IDLE, active_task_id=None, workload_delta=-1)

    def run_project(self, project_id: str) -> dict[str, Any]:
        """Run all pending/assigned tasks for a project in dependency order."""
        self.ensure_initialized()
        project = self.projects.get_project(project_id)
        self.projects.update_status(project.project_id, "RUNNING")

        executed_ids: list[str] = []
        while True:
            runnable = self.scheduler.next_runnable_tasks(project.project_id)
            if not runnable:
                break
            for task in runnable:
                self.execute_task(task.task_id)
                executed_ids.append(task.task_id)

        all_tasks = self.tasks.list_tasks(project_id=project.project_id)
        incomplete = [t for t in all_tasks if t.status != TaskStatus.COMPLETED]
        if incomplete:
            self.projects.update_status(project.project_id, "FAILED")
            raise TaskValidationError(
                f"Project {project.project_id} finished with {len(incomplete)} incomplete task(s)."
            )

        manifest_summary = {
            "project_id": project.project_id,
            "completed_at": utc_now_iso(),
            "tasks_completed": len(all_tasks),
            "outputs": self.project_memory.list_all(project.project_id),
        }
        self.projects.update_status(project.project_id, "COMPLETED", metadata_updates={"last_run": manifest_summary})
        self.echo.broadcast(
            sender="ZERO",
            project_id=project.project_id,
            content=f"Project {project.project_id} COMPLETED ({len(all_tasks)} tasks verified).",
        )
        return {
            "project": self.projects.get_project(project.project_id).to_dict(),
            "executed_tasks": executed_ids,
            "total_tasks": len(all_tasks),
        }

    def collaborate_project(
        self,
        project_id: str,
        resume_collab_id: str | None = None,
    ) -> dict[str, Any]:
        """Run chained ECHO-coordinated collaboration: NOVA -> ATLAS -> PIXEL -> SENTINEL -> ZERO."""
        self.ensure_initialized()
        project = self.projects.get_project(project_id)
        collab_id = resume_collab_id or f"COL-{uuid.uuid4().hex[:8].upper()}"
        project_dir = resolve_confined_path(self.config.root_dir, project.workspace_path)
        ctx = self._build_agent_context(project_dir)
        participants = ["NOVA", "ATLAS", "PIXEL", "SENTINEL", "ZERO"]

        with self.db.connect() as conn:
            existing_collab = conn.execute(
                "SELECT collab_id FROM collaboration_sessions WHERE collab_id = ?",
                (collab_id,),
            ).fetchone()
            if existing_collab is None:
                conn.execute(
                    """
                    INSERT INTO collaboration_sessions (
                        collab_id, project_id, objective, participants_json, status, summary, created_at, completed_at
                    ) VALUES (?, ?, ?, ?, 'RUNNING', NULL, ?, NULL)
                    """,
                    (collab_id, project.project_id, project.objective, self.db.dumps(participants), utc_now_iso()),
                )
            else:
                conn.execute(
                    "UPDATE collaboration_sessions SET status = 'RUNNING', completed_at = NULL WHERE collab_id = ?",
                    (collab_id,),
                )

        # Ensure any remaining deterministic project tasks are completed first if pending
        tasks = self.tasks.list_tasks(project_id=project.project_id)
        pending_tasks = [t for t in tasks if t.status != TaskStatus.COMPLETED]
        for t in pending_tasks:
            self.echo.delegate_task(
                sender="ZERO",
                receiver=t.assigned_agent,
                project_id=project.project_id,
                task_id=t.task_id,
                instruction=t.description,
                correlation_id=collab_id,
            )

        run_summary = self.run_project(project.project_id) if pending_tasks else {
            "project": self.projects.get_project(project.project_id).to_dict(),
            "executed_tasks": [],
            "total_tasks": len(tasks),
        }

        chain_specs: list[tuple[str, str | None, str, str]] = [
            (
                "NOVA",
                "ATLAS",
                "collab_nova_research",
                f"Research the project topic thoroughly: '{project.objective}'. Provide structured key facts, constraints, and references.",
            ),
            (
                "ATLAS",
                "PIXEL",
                "collab_atlas_plan",
                "Develop a concrete technical architecture and execution plan based strictly on NOVA's research findings.",
            ),
            (
                "PIXEL",
                "SENTINEL",
                "collab_pixel_direction",
                "Create a visual and creative production direction based on ATLAS's technical plan and NOVA's research.",
            ),
            (
                "SENTINEL",
                "ZERO",
                "collab_sentinel_review",
                "Critically review NOVA's research, ATLAS's technical plan, and PIXEL's creative direction; identify concrete gaps, risks, or problems.",
            ),
            (
                "ZERO",
                None,
                "collab_zero_consolidation",
                "Consolidate NOVA's research, ATLAS's plan, PIXEL's creative direction, and SENTINEL's QA findings into an executive decision.",
            ),
        ]

        agent_notes: list[dict[str, Any]] = []
        handoffs: list[dict[str, Any]] = []
        accumulated_outputs: dict[str, str] = {}
        failure_reason: str | None = None
        failure_category: str | None = None

        for agent_id, next_agent, mem_key, stage_instruction in chain_specs:
            agent = self.agents.get(agent_id)
            if resume_collab_id:
                saved = self.project_memory.get(project.project_id, mem_key)
                if (
                    isinstance(saved, dict)
                    and saved.get("collab_id") == collab_id
                    and str(saved.get("output", "")).strip()
                ):
                    saved_out = str(saved["output"]).strip()
                    accumulated_outputs[agent_id] = saved_out
                    agent_notes.append(
                        {
                            "agent_id": agent_id,
                            "role": agent.spec.role,
                            "llm_used": True,
                            "resumed": True,
                            "mode": "resumed_checkpoint",
                            "model_id": saved.get("model_id"),
                            "structured_output": saved.get("structured_output"),
                            "preceding_agents_read": [k for k in accumulated_outputs if k != agent_id],
                            "response": saved_out,
                        }
                    )
                    continue

            preceding_context = "\n\n".join(
                f"[{prev_id} Output]:\n{prev_text[:1000]}"
                for prev_id, prev_text in accumulated_outputs.items()
            )
            self.echo.send_request(
                sender="ZERO",
                receiver=agent_id,
                project_id=project.project_id,
                content=f"[{collab_id}] {stage_instruction}",
                idempotency_key=f"req:{collab_id}:{agent_id}",
                correlation_id=collab_id,
            )
            agent.set_behavior(self.db, BehaviorState.WORKING, active_task_id=None, workload_delta=1)
            try:
                thought = agent.think(
                    stage_instruction,
                    ctx,
                    project_id=project.project_id,
                    session_id=collab_id,
                    max_tokens=256,
                    require_structured=True,
                    extra_context=preceding_context,
                )
            finally:
                agent.set_behavior(self.db, BehaviorState.IDLE, active_task_id=None, workload_delta=-1)

            if not thought.get("llm_used") or not str(thought.get("output", "")).strip():
                failure_category = str(thought.get("failure_category") or "unavailable")
                failure_reason = str(thought.get("error") or "AI provider inference did not generate a response.")
                self.echo.notify_provider_failure(
                    sender=agent_id,
                    project_id=project.project_id,
                    provider_name=str(thought.get("backend") or self.providers.provider_config.provider),
                    failure_category=failure_category,
                    error_summary=f"[{collab_id}] {agent_id} halted: {failure_reason}",
                    correlation_id=collab_id,
                )
                agent_notes.append(
                    {
                        "agent_id": agent_id,
                        "role": agent.spec.role,
                        "llm_used": False,
                        "mode": thought.get("mode"),
                        "validation_status": thought.get("validation_status"),
                        "failure_category": failure_category,
                        "preceding_agents_read": list(accumulated_outputs.keys()),
                        "error": failure_reason,
                        "response": "",
                    }
                )
                break

            actual_output = str(thought["output"]).strip()
            accumulated_outputs[agent_id] = actual_output
            self.project_memory.set(
                project.project_id,
                mem_key,
                {
                    "collab_id": collab_id,
                    "agent_id": agent_id,
                    "model_id": thought.get("model_id"),
                    "backend": thought.get("backend"),
                    "structured_output": thought.get("structured_output"),
                    "output": actual_output,
                    "preceding_agents_read": list(k for k in accumulated_outputs if k != agent_id),
                },
            )
            self.echo.send_response(
                sender=agent_id,
                receiver="ZERO",
                project_id=project.project_id,
                content=actual_output[:3800],
                idempotency_key=f"resp:{collab_id}:{agent_id}",
                correlation_id=collab_id,
            )
            if next_agent:
                handoff_msg = self.echo.handoff(
                    sender=agent_id,
                    receiver=next_agent,
                    project_id=project.project_id,
                    content=actual_output[:3800],
                    idempotency_key=f"collab-handoff:{collab_id}:{agent_id}->{next_agent}",
                    correlation_id=collab_id,
                )
                handoffs.append(
                    {
                        "from": agent_id,
                        "to": next_agent,
                        "message_id": handoff_msg.message_id,
                        "correlation_id": collab_id,
                        "output_chars": len(actual_output),
                    }
                )
            agent_notes.append(
                {
                    "agent_id": agent_id,
                    "role": agent.spec.role,
                    "llm_used": True,
                    "mode": thought.get("mode"),
                    "model_id": thought.get("model_id"),
                    "structured_json_valid": thought.get("structured_json_valid"),
                    "structured_output": thought.get("structured_output"),
                    "preceding_agents_read": [k for k in accumulated_outputs if k != agent_id],
                    "ram_usage": thought.get("ram_usage"),
                    "response": actual_output,
                }
            )

        all_succeeded = len(accumulated_outputs) == len(participants) and failure_reason is None
        final_status = (
            "COMPLETED"
            if all_succeeded
            else (
                "AI_UNAVAILABLE"
                if failure_category
                in {
                    "missing_executable",
                    "missing_model",
                    "insufficient_ram",
                    "unreachable",
                    "not_configured",
                    "auth_failed",
                    "tls_error",
                }
                else "FAILED"
            )
        )
        summary_text = (
            f"Collaboration {collab_id} COMPLETED across {len(participants)} agents."
            if all_succeeded
            else f"Collaboration {collab_id} {final_status} ({failure_category}): {failure_reason}"
        )
        with self.db.connect() as conn:
            conn.execute(
                """
                UPDATE collaboration_sessions
                SET status = ?, summary = ?, completed_at = ?
                WHERE collab_id = ?
                """,
                (final_status, summary_text, utc_now_iso(), collab_id),
            )

        return {
            "ok": all_succeeded,
            "status": final_status,
            "collab_id": collab_id,
            "project_id": project.project_id,
            "llm_used": all_succeeded,
            "failure_category": failure_category,
            "error": failure_reason,
            "summary": summary_text,
            "tasks_total": run_summary["total_tasks"],
            "handoffs": handoffs,
            "agent_notes": agent_notes,
        }

    def run_single_agent(self, agent_id: str, objective: str | None = None) -> dict[str, Any]:
        """Create a focused ad-hoc task for an agent and execute it cleanly."""
        self.ensure_initialized()
        agent = self.agents.get(agent_id)
        title = objective or f"{agent.spec.agent_id} Ad-Hoc Execution"
        project = self.projects.create_project(
            title=title,
            objective=title,
            metadata={"mode": "single_agent", "agent": agent.spec.agent_id},
        )
        self.project_memory.set(project.project_id, "objective", title)
        task = self.tasks.create_task(
            project_id=project.project_id,
            assigned_agent=agent.spec.agent_id,
            description=title,
            priority=1,
            initial_status=TaskStatus.ASSIGNED,
        )
        completed = self.execute_task(task.task_id)
        self.projects.update_status(project.project_id, "COMPLETED")
        return {
            "project": self.projects.get_project(project.project_id).to_dict(),
            "task": completed.to_dict(),
        }
