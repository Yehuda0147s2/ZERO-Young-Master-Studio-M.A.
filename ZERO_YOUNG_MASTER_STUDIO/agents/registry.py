"""Agent registry persisting all 10 digital workforce agents in SQLite."""

from __future__ import annotations

from typing import Any

from agents.atlas import AtlasAgent
from agents.base_agent import BaseAgent, BehaviorState
from agents.echo import EchoAgent
from agents.editor import EditorAgent
from agents.motion import MotionAgent
from agents.nova import NovaAgent
from agents.pixel import PixelAgent
from agents.publisher import PublisherAgent
from agents.sentinel import SentinelAgent
from agents.vox import VoxAgent
from agents.zero import ZeroAgent
from communication.message_bus import EchoMessageBus
from memory.database import Database, utc_now_iso


def build_default_agents() -> list[BaseAgent]:
    return [
        ZeroAgent(),
        EchoAgent(),
        NovaAgent(),
        AtlasAgent(),
        PixelAgent(),
        MotionAgent(),
        VoxAgent(),
        EditorAgent(),
        SentinelAgent(),
        PublisherAgent(),
    ]


class AgentRegistry:
    """Manages agent registration, ECHO subscriptions, and SQLite state queries."""

    def __init__(self, db: Database, echo: EchoMessageBus) -> None:
        self.db = db
        self.echo = echo
        self._agents: dict[str, BaseAgent] = {}
        for agent in build_default_agents():
            self._agents[agent.spec.agent_id] = agent
            self.echo.subscribe(agent.spec.agent_id, agent.on_echo_message)

    def sync_to_database(self) -> int:
        """Upsert all 10 agents into the SQLite agents table."""
        now = utc_now_iso()
        with self.db.connect() as conn:
            for agent in self._agents.values():
                s = agent.spec
                conn.execute(
                    """
                    INSERT INTO agents (
                        agent_id, name, role, personality, system_instructions,
                        capabilities_json, tools_json, permissions_json,
                        input_contract_json, output_contract_json,
                        health_status, behavior_state, current_workload, active_task_id, updated_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'HEALTHY', ?, 0, NULL, ?)
                    ON CONFLICT(agent_id) DO UPDATE SET
                        name = excluded.name,
                        role = excluded.role,
                        personality = excluded.personality,
                        system_instructions = excluded.system_instructions,
                        capabilities_json = excluded.capabilities_json,
                        tools_json = excluded.tools_json,
                        permissions_json = excluded.permissions_json,
                        input_contract_json = excluded.input_contract_json,
                        output_contract_json = excluded.output_contract_json,
                        updated_at = excluded.updated_at
                    """,
                    (
                        s.agent_id,
                        s.name,
                        s.role,
                        s.personality,
                        s.system_instructions,
                        self.db.dumps(list(s.capabilities)),
                        self.db.dumps(list(s.tools)),
                        self.db.dumps(list(s.permissions)),
                        self.db.dumps(s.input_contract),
                        self.db.dumps(s.output_contract),
                        BehaviorState.IDLE.value,
                        now,
                    ),
                )
        return len(self._agents)

    def get(self, agent_id: str) -> BaseAgent:
        key = agent_id.strip().upper()
        if key not in self._agents:
            raise KeyError(f"Unknown agent: {agent_id}")
        return self._agents[key]

    def list_records(self) -> list[dict[str, Any]]:
        with self.db.connect() as conn:
            rows = conn.execute("SELECT * FROM agents ORDER BY rowid ASC").fetchall()
        records: list[dict[str, Any]] = []
        for row in rows:
            agent_obj = self._agents.get(row["agent_id"])
            records.append(
                {
                    "agent_id": row["agent_id"],
                    "name": row["name"],
                    "role": row["role"],
                    "personality": row["personality"],
                    "capabilities": self.db.loads(row["capabilities_json"], []),
                    "tools": self.db.loads(row["tools_json"], []),
                    "permissions": self.db.loads(row["permissions_json"], []),
                    "input_contract": self.db.loads(row["input_contract_json"], {}),
                    "output_contract": self.db.loads(row["output_contract_json"], {}),
                    "health_status": row["health_status"],
                    "behavior_state": row["behavior_state"],
                    "current_workload": int(row["current_workload"]),
                    "active_task_id": row["active_task_id"],
                    "workspace_room": agent_obj.spec.workspace_room if agent_obj else "",
                    "updated_at": row["updated_at"],
                }
            )
        return records
