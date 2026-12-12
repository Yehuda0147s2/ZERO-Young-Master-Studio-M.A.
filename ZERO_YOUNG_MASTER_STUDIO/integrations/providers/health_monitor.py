"""Provider health monitoring and SQLite audit logging without leaking secrets."""

from __future__ import annotations

import uuid
from typing import Any

from integrations.providers.base import AIProvider, ProviderHealthReport
from integrations.providers.config import redact_secret
from memory.database import Database, utc_now_iso


class ProviderHealthMonitor:
    """Checks provider availability and persists redacted health check events in SQLite."""

    def __init__(self, db: Database) -> None:
        self.db = db

    def check_provider(
        self,
        provider: AIProvider,
        *,
        timeout_seconds: int = 5,
        record_event: bool = True,
    ) -> ProviderHealthReport:
        report = provider.health_check(timeout_seconds=timeout_seconds)
        if record_event and self.db.is_initialized():
            self._persist_event(report)
        return report

    def _persist_event(self, report: ProviderHealthReport) -> None:
        try:
            with self.db.connect() as conn:
                exists = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='provider_health_events'"
                ).fetchone()
                if exists is None:
                    return
                conn.execute(
                    """
                    INSERT INTO provider_health_events (
                        event_id, provider_name, endpoint_mode, endpoint_url,
                        healthy, status_code, latency_ms, failure_category, detail, checked_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        f"HLTH-{uuid.uuid4().hex[:8].upper()}",
                        report.provider_name,
                        report.endpoint_mode,
                        redact_secret(report.base_url),
                        1 if report.available else 0,
                        report.status_code,
                        report.latency_ms,
                        report.failure_category,
                        redact_secret(report.error or report.version or ""),
                        utc_now_iso(),
                    ),
                )
        except Exception:
            pass

    def recent_events(self, limit: int = 20) -> list[dict[str, Any]]:
        safe_limit = max(1, min(200, int(limit)))
        if not self.db.is_initialized():
            return []
        with self.db.connect() as conn:
            exists = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='provider_health_events'"
            ).fetchone()
            if exists is None:
                return []
            rows = conn.execute(
                """
                SELECT event_id, provider_name, endpoint_mode, endpoint_url,
                       healthy, status_code, latency_ms, failure_category, detail, checked_at
                FROM provider_health_events
                ORDER BY checked_at DESC
                LIMIT ?
                """,
                (safe_limit,),
            ).fetchall()
        return [dict(r) for r in rows]
