"""Base agent model decoupling AI intelligence from digital-human behavior state."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from communication.message_bus import EchoMessageBus
from communication.message_models import EchoMessage, MessageType
from core.permissions import resolve_confined_path
from core.task_manager import TaskRecord
from core.tool_registry import ToolRegistry
from integrations.llm.model_manager import ModelManager
from integrations.llm.types import InferenceRequest
from integrations.providers.config import redact_secret
from memory.agent_memory import AgentMemoryStore
from memory.database import Database, utc_now_iso
from memory.memory_manager import MemoryManager
from memory.project_memory import ProjectMemoryStore


class BehaviorState(str, Enum):
    """Visual digital-human behavior state strictly bound to actual agent status."""

    IDLE = "IDLE"
    WORKING = "WORKING"
    WAITING = "WAITING"
    SPEAKING = "SPEAKING"
    COMPLETED = "COMPLETED"
    ERROR = "ERROR"


@dataclass(frozen=True)
class AgentSpec:
    agent_id: str
    name: str
    role: str
    personality: str
    system_instructions: str
    capabilities: tuple[str, ...]
    tools: tuple[str, ...]
    permissions: tuple[str, ...]
    input_contract: dict[str, str]
    output_contract: dict[str, str]
    workspace_room: str


@dataclass
class AgentExecutionResult:
    success: bool
    summary: str
    output_files: list[str] = field(default_factory=list)
    handoff_to: str | None = None
    error: str | None = None


@dataclass
class AgentContext:
    root_dir: Path
    project_dir: Path
    db: Database
    echo: EchoMessageBus
    agent_memory: AgentMemoryStore
    project_memory: ProjectMemoryStore
    model_manager: ModelManager | None = None
    memory_manager: MemoryManager | None = None
    tool_registry: ToolRegistry | None = None
    provider_manager: Any | None = None


class BaseAgent:
    """Base class for all ZERO studio workforce agents."""

    spec: AgentSpec

    def __init__(self, spec: AgentSpec) -> None:
        self.spec = spec
        self.inbox: list[EchoMessage] = []

    def on_echo_message(self, message: EchoMessage) -> None:
        """Handle incoming ECHO message without mutating external agent state."""
        self.inbox.append(message)

    def load_system_prompt(self) -> str:
        """Load dedicated role prompt markdown from agents/prompts/<agent>.md."""
        prompt_path = (
            Path(__file__).resolve().parent / "prompts" / f"{self.spec.agent_id.lower()}.md"
        )
        if prompt_path.is_file():
            return prompt_path.read_text(encoding="utf-8").strip()
        return f"Agent {self.spec.agent_id} ({self.spec.role}): {self.spec.system_instructions}"

    def authorized_tools(self) -> set[str]:
        """Derive concrete registered tool names permitted for this agent's role."""
        perms = set(self.spec.permissions)
        allowed: set[str] = {"workspace_list_files", "workspace_read_file", "memory_search"}
        if "read_codebase" in perms or self.spec.agent_id in {"ZERO", "ATLAS", "SENTINEL"}:
            allowed.add("ast_inspect_module")
        if perms & {"write_project_outputs", "write_qa_reports", "write_export_packages", "assign_tasks"}:
            allowed.add("workspace_write_artifact")
        if perms & {"assign_tasks", "route_messages", "approve_gates", "read_all_projects"} or "echo_bus" in self.spec.tools:
            allowed.add("echo_send_message")
        return allowed

    def ollama_tool_schemas(self, ctx: AgentContext) -> list[dict[str, Any]]:
        """Build Ollama tool schemas strictly for this agent's authorized registered tools."""
        if ctx.tool_registry is None:
            return []
        allowed = self.authorized_tools()
        schemas: list[dict[str, Any]] = []
        for meta in ctx.tool_registry.list_tools():
            if meta["name"] not in allowed:
                continue
            props: dict[str, Any] = {}
            required: list[str] = []
            for field_name, field_type in meta["input_schema"].items():
                optional = field_type.endswith("?")
                base_type = field_type[:-1] if optional else field_type
                json_type = "integer" if base_type == "integer" else ("object" if base_type == "object" else "string")
                props[field_name] = {"type": json_type}
                if not optional:
                    required.append(field_name)
            schemas.append(
                {
                    "type": "function",
                    "function": {
                        "name": meta["name"],
                        "description": meta["description"],
                        "parameters": {
                            "type": "object",
                            "properties": props,
                            "required": required,
                        },
                    },
                }
            )
        return schemas

    def invoke_tool(
        self,
        tool_name: str,
        payload: dict[str, Any],
        ctx: AgentContext,
        project_id: str | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        """Execute a registered safe tool under this agent's explicit role & permission policy."""
        from core.permissions import SecurityViolationError

        if ctx.tool_registry is None:
            raise RuntimeError("ToolRegistry is not attached to AgentContext.")
        if tool_name not in self.authorized_tools():
            raise SecurityViolationError(
                f"Agent {self.spec.agent_id} is not authorized to invoke tool {tool_name!r}."
            )
        return ctx.tool_registry.execute(
            tool_name=tool_name,
            agent_id=self.spec.agent_id,
            agent_permissions=self.spec.permissions,
            payload=payload,
            project_id=project_id,
            task_id=task_id,
        )

    @staticmethod
    def _extract_structured_output(text: str) -> tuple[dict[str, Any], bool]:
        """Extract JSON object from LLM response if present, returning (data, is_strict_json)."""
        cleaned = text.strip()
        if cleaned.startswith("```"):
            lines = cleaned.splitlines()
            if len(lines) >= 2 and lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines).strip()
        try:
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                return parsed, True
        except Exception:
            pass
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
                if isinstance(parsed, dict):
                    return parsed, True
            except Exception:
                pass
        return {"raw_text": text.strip()}, False

    def _execute_model_tool_calls(
        self,
        tool_calls: list[dict[str, Any]],
        ctx: AgentContext,
        project_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Route model-requested tool calls exclusively through ZERO's ToolRegistry permissions."""
        results: list[dict[str, Any]] = []
        for call in tool_calls[:4]:
            fn = call.get("function") if isinstance(call, dict) else None
            if not isinstance(fn, dict):
                continue
            name = str(fn.get("name", "")).strip()
            raw_args = fn.get("arguments", {})
            if isinstance(raw_args, str):
                try:
                    raw_args = json.loads(raw_args)
                except json.JSONDecodeError:
                    raw_args = {}
            args = raw_args if isinstance(raw_args, dict) else {}
            try:
                out = self.invoke_tool(name, args, ctx, project_id=project_id)
                results.append({"tool": name, "ok": True, "output": out})
            except Exception as exc:
                ctx.db.record_log(
                    level="WARNING",
                    component=self.spec.agent_id,
                    project_id=project_id,
                    message=redact_secret(f"Tool call blocked/failed [{name}]: {exc}"),
                )
                results.append({"tool": name, "ok": False, "error": str(exc)})
        return results

    def think(
        self,
        prompt: str,
        ctx: AgentContext,
        project_id: str | None = None,
        session_id: str | None = None,
        max_tokens: int = 384,
        require_structured: bool = True,
        extra_context: str = "",
        enable_tool_calls: bool = False,
    ) -> dict[str, Any]:
        """Run role-grounded reasoning with persistent memory, authorized tools, and configured AI provider."""
        sid = session_id or f"session-{self.spec.agent_id.lower()}"
        sys_prompt = self.load_system_prompt()
        recent_agent_mem = ctx.agent_memory.get(self.spec.agent_id, "recent_tasks", [])
        last_thought = ctx.agent_memory.get(self.spec.agent_id, "last_thought")
        authorized = sorted(self.authorized_tools())

        context_turns: list[dict[str, Any]] = []
        memory_matches: list[dict[str, Any]] = []
        if ctx.memory_manager is not None:
            context_turns = ctx.memory_manager.get_recent_context(sid, max_tokens=768, max_turns=6)
            search_res = ctx.memory_manager.search(project_id or prompt[:48], limit=4)
            memory_matches = search_res.get("matches", [])
            ctx.memory_manager.append_turn(
                session_id=sid,
                agent_id=self.spec.agent_id,
                role="user",
                content=prompt,
                project_id=project_id,
            )

        context_lines = [
            f"Agent ID: {self.spec.agent_id} | Role: {self.spec.role}",
            f"Capabilities: {', '.join(self.spec.capabilities)}",
            f"Authorized Tools: {', '.join(authorized)}",
            f"Recent completed tasks: {len(recent_agent_mem) if isinstance(recent_agent_mem, list) else 0}",
        ]
        if isinstance(last_thought, dict) and last_thought.get("prompt"):
            context_lines.append(f"Previous thought topic: {str(last_thought['prompt'])[:120]}")
        if project_id:
            proj_obj = ctx.project_memory.get(project_id, "objective", "")
            if proj_obj:
                context_lines.append(f"Project {project_id} objective: {proj_obj}")
        if memory_matches:
            mem_preview = "; ".join(f"{m['scope']}:{m['key']}={m['preview'][:80]}" for m in memory_matches[:3])
            context_lines.append(f"Relevant memory: {mem_preview}")
        if context_turns:
            history_preview = " | ".join(f"{t['role']}: {t['content'][:120]}" for t in context_turns[-4:])
            context_lines.append(f"Recent turns: {history_preview}")
        if extra_context.strip():
            context_lines.append(f"Preceding Handoff Context:\n{extra_context.strip()}")

        format_instruction = (
            '\nRespond with a valid JSON object containing keys: "agent", "role", "summary", "details", and "next_step".'
            if require_structured
            else ""
        )
        enriched_prompt = "\n".join(context_lines) + f"\n\nTask Prompt:\n{prompt}{format_instruction}"

        if ctx.provider_manager is None and ctx.model_manager is None:
            return {
                "agent_id": self.spec.agent_id,
                "role": self.spec.role,
                "llm_used": False,
                "mode": "unavailable",
                "validation_status": "missing_model_manager",
                "failure_category": "missing_model_manager",
                "unavailable": True,
                "error": "No ProviderManager or ModelManager attached.",
                "authorized_tools": authorized,
                "system_prompt_loaded": bool(sys_prompt),
                "context_turns_used": len(context_turns),
                "structured_output": {},
                "structured_json_valid": False,
                "tool_executions": [],
                "output": "",
            }

        req = InferenceRequest(
            prompt=enriched_prompt,
            system_prompt=sys_prompt,
            max_tokens=max_tokens,
        )
        tool_schemas = self.ollama_tool_schemas(ctx) if (enable_tool_calls and ctx.provider_manager is not None) else None
        if ctx.provider_manager is not None:
            resp = ctx.provider_manager.infer_for_agent(
                self.spec.agent_id,
                req,
                tools=tool_schemas,
            )
        else:
            resp = ctx.model_manager.infer_for_agent(self.spec.agent_id, req)  # type: ignore[union-attr]

        tool_results: list[dict[str, Any]] = []
        raw_tool_calls = resp.metadata.get("tool_calls") if isinstance(resp.metadata, dict) else None
        if resp.ok and isinstance(raw_tool_calls, list) and raw_tool_calls:
            tool_results = self._execute_model_tool_calls(raw_tool_calls, ctx, project_id=project_id)
            if not resp.text.strip() and ctx.provider_manager is not None:
                followup_req = InferenceRequest(
                    prompt=(
                        f"{enriched_prompt}\n\nTool Execution Results:\n"
                        f"{json.dumps(tool_results, ensure_ascii=False)[:2500]}\n"
                        "Synthesize the final answer based strictly on these tool results."
                    ),
                    system_prompt=sys_prompt,
                    max_tokens=max_tokens,
                )
                resp = ctx.provider_manager.infer_for_agent(self.spec.agent_id, followup_req)

        structured, is_strict_json = self._extract_structured_output(resp.text) if resp.ok else ({}, False)

        if resp.ok:
            assistant_text = resp.text.strip() or json.dumps({"tool_executions": tool_results}, ensure_ascii=False)
            if ctx.memory_manager is not None and assistant_text:
                ctx.memory_manager.append_turn(
                    session_id=sid,
                    agent_id=self.spec.agent_id,
                    role="assistant",
                    content=assistant_text,
                    project_id=project_id,
                )
            thought_record = {
                "prompt": prompt[:300],
                "project_id": project_id,
                "model_id": resp.model_id,
                "backend": resp.backend,
                "output": resp.text[:1500],
                "structured_output": structured,
                "structured_json_valid": is_strict_json,
                "tool_executions": tool_results,
                "recorded_at": utc_now_iso(),
            }
            ctx.agent_memory.set(self.spec.agent_id, "last_thought", thought_record)
            history = ctx.agent_memory.get(self.spec.agent_id, "thought_history", [])
            if not isinstance(history, list):
                history = []
            history.append(thought_record)
            ctx.agent_memory.set(self.spec.agent_id, "thought_history", history[-15:])
        else:
            ctx.db.record_log(
                level="WARNING" if resp.unavailable else "ERROR",
                component=self.spec.agent_id,
                project_id=project_id,
                message=redact_secret(f"Agent think failed ({resp.failure_category}): {resp.error}"),
            )

        return {
            "agent_id": self.spec.agent_id,
            "role": self.spec.role,
            "llm_used": resp.ok,
            "mode": resp.backend if resp.ok else (resp.failure_category or "error"),
            "backend": resp.backend,
            "validation_status": resp.validation_status,
            "failure_category": resp.failure_category,
            "model_id": resp.model_id,
            "unavailable": resp.unavailable,
            "tokens_generated": resp.tokens_generated,
            "duration_ms": resp.duration_ms,
            "ram_usage": resp.ram_usage,
            "error": redact_secret(resp.error or "") if resp.error else None,
            "authorized_tools": authorized,
            "system_prompt_loaded": bool(sys_prompt),
            "context_turns_used": len(context_turns),
            "memory_matches_used": len(memory_matches),
            "structured_output": structured,
            "structured_json_valid": is_strict_json,
            "tool_executions": tool_results,
            "output": resp.text,
        }

    def set_behavior(
        self,
        db: Database,
        state: BehaviorState,
        active_task_id: str | None = None,
        workload_delta: int = 0,
    ) -> None:
        with db.connect() as conn:
            row = conn.execute(
                "SELECT current_workload FROM agents WHERE agent_id = ?",
                (self.spec.agent_id,),
            ).fetchone()
            current_workload = int(row["current_workload"]) if row else 0
            next_workload = max(0, current_workload + workload_delta)
            conn.execute(
                """
                UPDATE agents
                SET behavior_state = ?, active_task_id = ?, current_workload = ?, updated_at = ?
                WHERE agent_id = ?
                """,
                (state.value, active_task_id, next_workload, utc_now_iso(), self.spec.agent_id),
            )

    def execute(self, task: TaskRecord, ctx: AgentContext) -> AgentExecutionResult:
        """Execute assigned task and write verified output artifact(s) to project workspace."""
        raise NotImplementedError(f"{self.spec.agent_id} must implement execute().")

    def _write_project_artifact(
        self,
        ctx: AgentContext,
        relative_filename: str,
        content: str,
    ) -> str:
        """Safely write an artifact inside the project's outputs/ directory and return root-relative path."""
        outputs_dir = resolve_confined_path(ctx.project_dir, "outputs")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        target = resolve_confined_path(outputs_dir, relative_filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return str(target.relative_to(ctx.root_dir))

    def _write_json_artifact(
        self,
        ctx: AgentContext,
        relative_filename: str,
        payload: dict[str, Any],
    ) -> str:
        return self._write_project_artifact(
            ctx,
            relative_filename,
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        )

    def _communicate_handoff(
        self,
        ctx: AgentContext,
        project_id: str,
        receiver: str,
        summary: str,
        attachments: list[str],
        task_id: str,
    ) -> None:
        self.set_behavior(ctx.db, BehaviorState.SPEAKING, active_task_id=task_id)
        ctx.echo.handoff(
            sender=self.spec.agent_id,
            receiver=receiver,
            project_id=project_id,
            content=summary,
            attachments=attachments,
            idempotency_key=f"handoff:{project_id}:{task_id}:{self.spec.agent_id}->{receiver}",
        )

    def _record_completion_memory(
        self,
        ctx: AgentContext,
        task: TaskRecord,
        outputs: list[str],
        summary: str,
    ) -> None:
        history = ctx.agent_memory.get(self.spec.agent_id, "recent_tasks", [])
        if not isinstance(history, list):
            history = []
        history.append(
            {
                "task_id": task.task_id,
                "project_id": task.project_id,
                "outputs": outputs,
                "summary": summary,
                "completed_at": utc_now_iso(),
            }
        )
        ctx.agent_memory.set(self.spec.agent_id, "recent_tasks", history[-25:])
        ctx.echo.send(
            sender=self.spec.agent_id,
            receiver="ZERO",
            project_id=task.project_id,
            message_type=MessageType.WORK_SUMMARY,
            content=summary,
            attachments=outputs,
            idempotency_key=f"summary:{task.project_id}:{task.task_id}:{self.spec.agent_id}",
        )
