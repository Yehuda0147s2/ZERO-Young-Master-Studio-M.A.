"""Secure tool registry with schema validation, permissions, timeouts, and SQLite audit logs."""

from __future__ import annotations

import ast
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable

from core.permissions import SecurityViolationError, resolve_confined_path, sanitize_text_input
from memory.database import Database, utc_now_iso


class PermissionLevel(str, Enum):
    READ_ONLY = "READ_ONLY"
    WORKSPACE_WRITE = "WORKSPACE_WRITE"
    ORCHESTRATION = "ORCHESTRATION"


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    input_schema: dict[str, str]
    output_schema: dict[str, str]
    permission_level: PermissionLevel
    timeout_seconds: int
    handler: Callable[[dict[str, Any]], dict[str, Any]]

    def to_metadata(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
            "output_schema": self.output_schema,
            "permission_level": self.permission_level.value,
            "timeout_seconds": self.timeout_seconds,
        }


class ToolExecutionError(RuntimeError):
    """Raised when tool authorization, input validation, or execution fails."""


class ToolRegistry:
    """Central registry enforcing bounded, auditable tool execution for agents."""

    def __init__(self, db: Database, root_dir: Path) -> None:
        self.db = db
        self.root_dir = root_dir.resolve()
        self._tools: dict[str, ToolDefinition] = {}

    def register(self, tool: ToolDefinition) -> None:
        self._tools[tool.name] = tool

    def list_tools(self) -> list[dict[str, Any]]:
        return [self._tools[k].to_metadata() for k in sorted(self._tools.keys())]

    def get(self, name: str) -> ToolDefinition:
        if name not in self._tools:
            raise KeyError(f"Unknown tool: {name}")
        return self._tools[name]

    def execute(
        self,
        tool_name: str,
        agent_id: str,
        agent_permissions: tuple[str, ...] | list[str],
        payload: dict[str, Any],
        project_id: str | None = None,
        task_id: str | None = None,
    ) -> dict[str, Any]:
        tool = self.get(tool_name)
        self._check_permission(tool.permission_level, agent_permissions, agent_id, tool_name)
        self._validate_schema(tool.input_schema, payload, tool_name)

        exec_id = f"TL-{uuid.uuid4().hex[:8].upper()}"
        started = time.monotonic()
        status = "COMPLETED"
        error_info: str | None = None
        output: dict[str, Any] = {}

        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(tool.handler, dict(payload))
                output = future.result(timeout=max(1, tool.timeout_seconds))
        except FuturesTimeoutError:
            status = "TIMEOUT"
            error_info = f"Tool {tool_name} exceeded timeout of {tool.timeout_seconds}s."
        except Exception as exc:
            status = "FAILED"
            error_info = str(exc)

        duration_ms = int((time.monotonic() - started) * 1000)
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO tool_executions (
                    exec_id, tool_name, agent_id, project_id, task_id,
                    status, input_json, output_json, error_info, duration_ms, executed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    exec_id,
                    tool_name,
                    agent_id,
                    project_id,
                    task_id,
                    status,
                    self.db.dumps(payload),
                    self.db.dumps(output),
                    error_info,
                    duration_ms,
                    utc_now_iso(),
                ),
            )

        if status != "COMPLETED":
            raise ToolExecutionError(error_info or f"Tool {tool_name} failed.")
        return output

    @staticmethod
    def _check_permission(
        level: PermissionLevel,
        agent_permissions: tuple[str, ...] | list[str],
        agent_id: str,
        tool_name: str,
    ) -> None:
        perms = set(agent_permissions)
        if level == PermissionLevel.READ_ONLY:
            return
        if level == PermissionLevel.WORKSPACE_WRITE:
            allowed = {"write_project_outputs", "write_qa_reports", "write_export_packages", "assign_tasks"}
            if perms & allowed:
                return
        if level == PermissionLevel.ORCHESTRATION:
            allowed = {"assign_tasks", "route_messages", "approve_gates", "read_all_projects"}
            if perms & allowed:
                return
        # Allow all registered studio agents to read/route via ECHO when explicitly permitted
        if tool_name == "echo_send_message" and perms:
            return
        raise SecurityViolationError(
            f"Agent {agent_id} lacks {level.value} permission to execute tool {tool_name!r}."
        )

    @staticmethod
    def _validate_schema(schema: dict[str, str], payload: dict[str, Any], tool_name: str) -> None:
        if not isinstance(payload, dict):
            raise ToolExecutionError(f"Tool {tool_name} input must be a JSON object.")
        for key, expected_type in schema.items():
            if expected_type.endswith("?"):
                if key not in payload or payload[key] is None:
                    continue
                expected = expected_type[:-1]
            else:
                if key not in payload or payload[key] is None:
                    raise ToolExecutionError(f"Tool {tool_name} missing required field: {key}")
                expected = expected_type

            val = payload[key]
            if expected == "string" and not isinstance(val, str):
                raise ToolExecutionError(f"Tool {tool_name} field {key!r} must be a string.")
            if expected == "integer" and not isinstance(val, int):
                raise ToolExecutionError(f"Tool {tool_name} field {key!r} must be an integer.")
            if expected == "object" and not isinstance(val, dict):
                raise ToolExecutionError(f"Tool {tool_name} field {key!r} must be an object.")


def register_builtin_tools(
    registry: ToolRegistry,
    root_dir: Path,
    memory_search_fn: Callable[[str, int], dict[str, Any]],
) -> None:
    """Register safe local workspace, memory, and inspection tools (no unrestricted shell)."""

    def _list_files(args: dict[str, Any]) -> dict[str, Any]:
        rel_dir = str(args.get("relative_dir", "projects"))
        target = resolve_confined_path(root_dir, rel_dir)
        if not target.exists():
            return {"files": [], "directory": str(target.relative_to(root_dir))}
        files = sorted(
            str(p.relative_to(root_dir))
            for p in target.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts
        )[:100]
        return {"files": files, "directory": str(target.relative_to(root_dir))}

    def _read_file(args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_confined_path(root_dir, str(args["relative_path"]))
        if not target.is_file():
            raise FileNotFoundError(f"File not found: {args['relative_path']}")
        text = target.read_text(encoding="utf-8", errors="replace")[:8000]
        return {"relative_path": str(target.relative_to(root_dir)), "content": text}

    def _write_artifact(args: dict[str, Any]) -> dict[str, Any]:
        proj_id = sanitize_text_input(str(args["project_id"]), max_length=64)
        filename = sanitize_text_input(str(args["filename"]), max_length=120)
        content = str(args["content"])
        outputs_dir = resolve_confined_path(root_dir, f"projects/{proj_id}/outputs")
        outputs_dir.mkdir(parents=True, exist_ok=True)
        target = resolve_confined_path(outputs_dir, filename)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
        return {"path": str(target.relative_to(root_dir)), "bytes": target.stat().st_size}

    def _memory_search(args: dict[str, Any]) -> dict[str, Any]:
        query = sanitize_text_input(str(args["query"]), max_length=200)
        limit = int(args.get("limit", 10))
        return memory_search_fn(query, limit)

    def _ast_inspect(args: dict[str, Any]) -> dict[str, Any]:
        target = resolve_confined_path(root_dir, str(args["relative_path"]))
        if not target.is_file() or target.suffix != ".py":
            raise ValueError("ast_inspect_module requires an existing .py file inside workspace.")
        tree = ast.parse(target.read_text(encoding="utf-8"), filename=str(target))
        classes = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        functions = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        return {"relative_path": str(target.relative_to(root_dir)), "classes": classes, "functions": functions}

    registry.register(
        ToolDefinition(
            name="workspace_list_files",
            description="List files inside a confined studio workspace directory.",
            input_schema={"relative_dir": "string?"},
            output_schema={"files": "array", "directory": "string"},
            permission_level=PermissionLevel.READ_ONLY,
            timeout_seconds=5,
            handler=_list_files,
        )
    )
    registry.register(
        ToolDefinition(
            name="workspace_read_file",
            description="Read a bounded UTF-8 file inside the studio workspace.",
            input_schema={"relative_path": "string"},
            output_schema={"relative_path": "string", "content": "string"},
            permission_level=PermissionLevel.READ_ONLY,
            timeout_seconds=5,
            handler=_read_file,
        )
    )
    registry.register(
        ToolDefinition(
            name="workspace_write_artifact",
            description="Write a verified deliverable inside projects/<id>/outputs/.",
            input_schema={"project_id": "string", "filename": "string", "content": "string"},
            output_schema={"path": "string", "bytes": "integer"},
            permission_level=PermissionLevel.WORKSPACE_WRITE,
            timeout_seconds=5,
            handler=_write_artifact,
        )
    )
    registry.register(
        ToolDefinition(
            name="memory_search",
            description="Search persistent agent, project, and conversation memory.",
            input_schema={"query": "string", "limit": "integer?"},
            output_schema={"matches": "array"},
            permission_level=PermissionLevel.READ_ONLY,
            timeout_seconds=5,
            handler=_memory_search,
        )
    )
    registry.register(
        ToolDefinition(
            name="ast_inspect_module",
            description="Parse Python module AST to list top-level classes and functions.",
            input_schema={"relative_path": "string"},
            output_schema={"classes": "array", "functions": "array"},
            permission_level=PermissionLevel.READ_ONLY,
            timeout_seconds=5,
            handler=_ast_inspect,
        )
    )
