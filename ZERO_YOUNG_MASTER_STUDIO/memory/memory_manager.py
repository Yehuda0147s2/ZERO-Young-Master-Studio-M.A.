"""Unified memory manager: short-term conversation turns, agent memory, project memory, and search."""

from __future__ import annotations

import math
import uuid
from typing import Any

from core.permissions import sanitize_text_input
from memory.agent_memory import AgentMemoryStore
from memory.database import Database, utc_now_iso
from memory.project_memory import ProjectMemoryStore


def estimate_tokens(text: str) -> int:
    return max(1, (len(text) + 3) // 4)


def cosine_similarity(vec_a: list[float], vec_b: list[float]) -> float:
    if not vec_a or not vec_b or len(vec_a) != len(vec_b):
        return 0.0
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


class MemoryManager:
    """Manages short-term conversation windows and unified local SQLite memory search."""

    def __init__(self, db: Database) -> None:
        self.db = db
        self.agent_memory = AgentMemoryStore(db)
        self.project_memory = ProjectMemoryStore(db)

    def append_turn(
        self,
        session_id: str,
        agent_id: str,
        role: str,
        content: str,
        project_id: str | None = None,
    ) -> dict[str, Any]:
        clean = sanitize_text_input(content, max_length=6000)
        tokens = estimate_tokens(clean)
        now = utc_now_iso()
        with self.db.connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO conversation_memory (
                    session_id, project_id, agent_id, role, content, token_estimate, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (session_id, project_id, agent_id.upper(), role, clean, tokens, now),
            )
            turn_id = cur.lastrowid
        return {
            "turn_id": turn_id,
            "session_id": session_id,
            "project_id": project_id,
            "agent_id": agent_id.upper(),
            "role": role,
            "content": clean,
            "token_estimate": tokens,
            "created_at": now,
        }

    def get_recent_context(
        self,
        session_id: str,
        max_tokens: int = 1024,
        max_turns: int = 12,
    ) -> list[dict[str, Any]]:
        """Retrieve newest conversation turns staying strictly within max_tokens budget."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT turn_id, session_id, project_id, agent_id, role, content, token_estimate, created_at
                FROM conversation_memory
                WHERE session_id = ?
                ORDER BY turn_id DESC
                LIMIT ?
                """,
                (session_id, max(1, max_turns)),
            ).fetchall()

        selected: list[dict[str, Any]] = []
        used_tokens = 0
        for row in rows:
            t_est = int(row["token_estimate"])
            if selected and used_tokens + t_est > max_tokens:
                break
            selected.append(dict(row))
            used_tokens += t_est
        selected.reverse()
        return selected

    def store_embedding(
        self,
        *,
        scope: str,
        owner_id: str,
        memory_key: str,
        source_text: str,
        model_name: str,
        provider_name: str,
        vector: list[float],
    ) -> dict[str, Any]:
        """Store an embedding vector in SQLite for offline semantic recall."""
        if not vector:
            raise ValueError("Embedding vector must be non-empty.")
        clean_text = sanitize_text_input(source_text, max_length=6000)
        embedding_id = f"EMB-{uuid.uuid4().hex[:10].upper()}"
        now = utc_now_iso()
        with self.db.connect() as conn:
            conn.execute(
                """
                INSERT INTO memory_embeddings (
                    embedding_id, scope, owner_id, memory_key, source_text,
                    model_name, provider_name, vector_json, dimensions, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    embedding_id,
                    scope,
                    owner_id,
                    memory_key,
                    clean_text,
                    model_name,
                    provider_name,
                    self.db.dumps([float(x) for x in vector]),
                    len(vector),
                    now,
                ),
            )
        return {
            "embedding_id": embedding_id,
            "scope": scope,
            "owner_id": owner_id,
            "memory_key": memory_key,
            "model_name": model_name,
            "provider_name": provider_name,
            "dimensions": len(vector),
            "created_at": now,
        }

    def semantic_search(
        self,
        query_vector: list[float],
        *,
        limit: int = 10,
        scope: str | None = None,
        min_score: float = -1.0,
    ) -> list[dict[str, Any]]:
        """Rank stored SQLite memory embeddings by cosine similarity."""
        if not query_vector:
            return []
        with self.db.connect() as conn:
            exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='memory_embeddings'"
            ).fetchone()
            if exists is None:
                return []
            if scope:
                rows = conn.execute(
                    """
                    SELECT embedding_id, scope, owner_id, memory_key, source_text,
                           model_name, provider_name, vector_json, dimensions, created_at
                    FROM memory_embeddings
                    WHERE scope = ?
                    ORDER BY created_at DESC
                    LIMIT 500
                    """,
                    (scope,),
                ).fetchall()
            else:
                rows = conn.execute(
                    """
                    SELECT embedding_id, scope, owner_id, memory_key, source_text,
                           model_name, provider_name, vector_json, dimensions, created_at
                    FROM memory_embeddings
                    ORDER BY created_at DESC
                    LIMIT 500
                    """
                ).fetchall()

        scored: list[dict[str, Any]] = []
        for r in rows:
            vec = self.db.loads(r["vector_json"], [])
            if not isinstance(vec, list) or len(vec) != len(query_vector):
                continue
            score = cosine_similarity(query_vector, vec)
            if score >= min_score:
                scored.append(
                    {
                        "embedding_id": r["embedding_id"],
                        "scope": r["scope"],
                        "owner": r["owner_id"],
                        "key": r["memory_key"],
                        "preview": r["source_text"][:240],
                        "model_name": r["model_name"],
                        "provider_name": r["provider_name"],
                        "score": round(score, 6),
                        "timestamp": r["created_at"],
                    }
                )
        scored.sort(key=lambda item: item["score"], reverse=True)
        return scored[: max(1, min(50, int(limit)))]

    def inspect_summary(self) -> dict[str, Any]:
        with self.db.connect() as conn:
            conv_cnt = int(conn.execute("SELECT COUNT(*) FROM conversation_memory").fetchone()[0])
            agent_cnt = int(conn.execute("SELECT COUNT(*) FROM agent_memory").fetchone()[0])
            proj_cnt = int(conn.execute("SELECT COUNT(*) FROM project_memory").fetchone()[0])
            task_cnt = int(conn.execute("SELECT COUNT(*) FROM tasks").fetchone()[0])
            tool_cnt = int(conn.execute("SELECT COUNT(*) FROM tool_executions").fetchone()[0])
            emb_table = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='memory_embeddings'"
            ).fetchone()
            emb_cnt = (
                int(conn.execute("SELECT COUNT(*) FROM memory_embeddings").fetchone()[0])
                if emb_table is not None
                else 0
            )
            recent_turns = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT turn_id, session_id, agent_id, role, token_estimate, created_at
                    FROM conversation_memory
                    ORDER BY turn_id DESC
                    LIMIT 10
                    """
                ).fetchall()
            ]
        return {
            "counts": {
                "conversation_turns": conv_cnt,
                "agent_memory_entries": agent_cnt,
                "project_memory_entries": proj_cnt,
                "task_history_records": task_cnt,
                "tool_executions": tool_cnt,
                "memory_embeddings": emb_cnt,
            },
            "recent_conversation_turns": recent_turns,
        }

    def search(self, query: str, limit: int = 20) -> dict[str, Any]:
        clean = sanitize_text_input(query, max_length=200)
        pattern = f"%{clean}%"
        cap = max(1, min(50, int(limit)))
        matches: list[dict[str, Any]] = []

        with self.db.connect() as conn:
            for r in conn.execute(
                """
                SELECT agent_id, memory_key, memory_value_json, updated_at
                FROM agent_memory
                WHERE memory_key LIKE ? OR memory_value_json LIKE ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (pattern, pattern, cap),
            ).fetchall():
                matches.append(
                    {
                        "scope": "agent_memory",
                        "owner": r["agent_id"],
                        "key": r["memory_key"],
                        "preview": r["memory_value_json"][:240],
                        "timestamp": r["updated_at"],
                    }
                )

            for r in conn.execute(
                """
                SELECT project_id, memory_key, memory_value_json, updated_at
                FROM project_memory
                WHERE memory_key LIKE ? OR memory_value_json LIKE ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (pattern, pattern, cap),
            ).fetchall():
                matches.append(
                    {
                        "scope": "project_memory",
                        "owner": r["project_id"],
                        "key": r["memory_key"],
                        "preview": r["memory_value_json"][:240],
                        "timestamp": r["updated_at"],
                    }
                )

            for r in conn.execute(
                """
                SELECT session_id, agent_id, role, content, created_at
                FROM conversation_memory
                WHERE content LIKE ?
                ORDER BY turn_id DESC
                LIMIT ?
                """,
                (pattern, cap),
            ).fetchall():
                matches.append(
                    {
                        "scope": "conversation_memory",
                        "owner": f"{r['agent_id']} ({r['session_id']})",
                        "key": r["role"],
                        "preview": r["content"][:240],
                        "timestamp": r["created_at"],
                    }
                )

            for r in conn.execute(
                """
                SELECT task_id, project_id, assigned_agent, description, status, updated_at
                FROM tasks
                WHERE description LIKE ?
                ORDER BY updated_at DESC
                LIMIT ?
                """,
                (pattern, cap),
            ).fetchall():
                matches.append(
                    {
                        "scope": "task_history",
                        "owner": f"{r['assigned_agent']} ({r['project_id']})",
                        "key": f"{r['task_id']} [{r['status']}]",
                        "preview": r["description"][:240],
                        "timestamp": r["updated_at"],
                    }
                )

        return {"query": clean, "count": len(matches[:cap]), "matches": matches[:cap]}
