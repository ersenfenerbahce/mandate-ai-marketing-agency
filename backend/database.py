from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

from backend.config import DB_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:10]}"


class AgencyDB:
    """SQLite persistence layer with strict CEO-gated agency state and audit ledger."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_schema(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agency_state (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    status TEXT NOT NULL DEFAULT 'OPERATIONAL',
                    kill_reason TEXT NOT NULL DEFAULT '',
                    total_tokens INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_usd REAL NOT NULL DEFAULT 0.0,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS deals (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    partner_name TEXT NOT NULL,
                    deal_summary TEXT NOT NULL,
                    value_proposition TEXT NOT NULL,
                    target_audience TEXT NOT NULL,
                    tone TEXT NOT NULL DEFAULT 'Bold, executive, high-signal',
                    cta TEXT NOT NULL DEFAULT 'Learn more via link in bio',
                    platforms_json TEXT NOT NULL,
                    budget_usd REAL NOT NULL DEFAULT 0.0,
                    status TEXT NOT NULL DEFAULT 'DRAFT',
                    ceo_notes TEXT NOT NULL DEFAULT '',
                    meeting_summary TEXT NOT NULL DEFAULT '',
                    strategy_json TEXT NOT NULL DEFAULT '{}',
                    approved_at TEXT,
                    activated_at TEXT,
                    terminated_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS deliverables (
                    id TEXT PRIMARY KEY,
                    deal_id TEXT NOT NULL REFERENCES deals(id) ON DELETE CASCADE,
                    agent_role TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    platform TEXT NOT NULL,
                    title TEXT NOT NULL,
                    body TEXT NOT NULL,
                    hashtags_json TEXT NOT NULL DEFAULT '[]',
                    metadata_json TEXT NOT NULL DEFAULT '{}',
                    media_path TEXT NOT NULL DEFAULT '',
                    version INTEGER NOT NULL DEFAULT 1,
                    approval_status TEXT NOT NULL DEFAULT 'PENDING_CEO',
                    ceo_feedback TEXT NOT NULL DEFAULT '',
                    publish_status TEXT NOT NULL DEFAULT 'LOCKED',
                    publish_result_json TEXT NOT NULL DEFAULT '{}',
                    scheduled_for TEXT NOT NULL DEFAULT '',
                    published_at TEXT,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS command_ledger (
                    id TEXT PRIMARY KEY,
                    actor TEXT NOT NULL,
                    command TEXT NOT NULL,
                    deal_id TEXT NOT NULL DEFAULT '',
                    deliverable_id TEXT NOT NULL DEFAULT '',
                    detail TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                """
            )
            now = utc_now()
            conn.execute(
                """
                INSERT OR IGNORE INTO agency_state (id, status, kill_reason, total_tokens, estimated_cost_usd, updated_at)
                VALUES (1, 'OPERATIONAL', '', 0, 0.0, ?)
                """,
                (now,),
            )

    # ---- Agency Global State & Settings ----

    def get_agency_state(self) -> dict[str, Any]:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM agency_state WHERE id = 1").fetchone()
            return dict(row)

    def set_agency_status(self, status: str, reason: str = "") -> dict[str, Any]:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE agency_state SET status = ?, kill_reason = ?, updated_at = ? WHERE id = 1",
                (status, reason, now),
            )
            if status == "FROZEN":
                # Freeze all active deals immediately so nothing executes while halted.
                conn.execute(
                    "UPDATE deals SET status = 'PAUSED', updated_at = ? WHERE status = 'ACTIVE'",
                    (now,),
                )
        self.log_command(
            actor="CEO",
            command="GLOBAL_KILL_SWITCH" if status == "FROZEN" else "GLOBAL_RESUME",
            detail=reason or f"Agency master switch set to {status}",
        )
        return self.get_agency_state()

    def record_usage(self, tokens: int, cost_usd: float = 0.0) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """
                UPDATE agency_state
                SET total_tokens = total_tokens + ?,
                    estimated_cost_usd = estimated_cost_usd + ?,
                    updated_at = ?
                WHERE id = 1
                """,
                (max(0, int(tokens)), max(0.0, float(cost_usd)), now),
            )

    def get_settings(self) -> dict[str, str]:
        with self.connect() as conn:
            rows = conn.execute("SELECT key, value FROM settings").fetchall()
            return {r["key"]: r["value"] for r in rows}

    def update_settings(self, updates: dict[str, str]) -> dict[str, str]:
        now = utc_now()
        with self.connect() as conn:
            for k, v in updates.items():
                if v is None:
                    continue
                conn.execute(
                    """
                    INSERT INTO settings (key, value, updated_at)
                    VALUES (?, ?, ?)
                    ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at
                    """,
                    (k.strip(), str(v).strip(), now),
                )
        return self.get_settings()

    # ---- Command Ledger ----

    def log_command(
        self,
        actor: str,
        command: str,
        detail: str,
        deal_id: str = "",
        deliverable_id: str = "",
    ) -> dict[str, Any]:
        entry = {
            "id": new_id("cmd"),
            "actor": actor,
            "command": command,
            "deal_id": deal_id,
            "deliverable_id": deliverable_id,
            "detail": detail,
            "created_at": utc_now(),
        }
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO command_ledger (id, actor, command, deal_id, deliverable_id, detail, created_at)
                VALUES (:id, :actor, :command, :deal_id, :deliverable_id, :detail, :created_at)
                """,
                entry,
            )
        return entry

    def list_ledger(self, limit: int = 80, deal_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if deal_id:
                rows = conn.execute(
                    "SELECT * FROM command_ledger WHERE deal_id = ? ORDER BY created_at DESC LIMIT ?",
                    (deal_id, limit),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM command_ledger ORDER BY created_at DESC LIMIT ?",
                    (limit,),
                ).fetchall()
            return [dict(r) for r in rows]

    # ---- Deals ----

    def _hydrate_deal(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["platforms"] = json.loads(d.pop("platforms_json") or "[]")
        d["strategy"] = json.loads(d.pop("strategy_json") or "{}")
        return d

    def create_deal(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        deal_id = new_id("deal")
        platforms = payload.get("platforms") or ["x", "tiktok", "youtube", "linkedin"]
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO deals (
                    id, title, partner_name, deal_summary, value_proposition,
                    target_audience, tone, cta, platforms_json, budget_usd,
                    status, ceo_notes, meeting_summary, strategy_json,
                    created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, '', '{}', ?, ?)
                """,
                (
                    deal_id,
                    payload["title"].strip(),
                    payload["partner_name"].strip(),
                    payload["deal_summary"].strip(),
                    payload["value_proposition"].strip(),
                    payload["target_audience"].strip(),
                    payload.get("tone", "Bold, executive, high-signal").strip(),
                    payload.get("cta", "Check the announcement link in bio").strip(),
                    json.dumps(platforms),
                    float(payload.get("budget_usd", 0.0)),
                    payload.get("ceo_notes", "").strip(),
                    now,
                    now,
                ),
            )
        self.log_command(
            actor="CEO",
            command="CREATE_DEAL",
            deal_id=deal_id,
            detail=f"Logged new signed deal '{payload['title']}' with {payload['partner_name']} (status: DRAFT — awaiting CEO launch order).",
        )
        return self.get_deal(deal_id)  # type: ignore[return-value]

    def get_deal(self, deal_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
            if not row:
                return None
            deal = self._hydrate_deal(row)
            deliverables = self.list_deliverables(deal_id)
            deal["deliverables"] = deliverables
            deal["counts"] = {
                "total": len(deliverables),
                "pending": sum(1 for x in deliverables if x["approval_status"] == "PENDING_CEO"),
                "approved": sum(1 for x in deliverables if x["approval_status"] == "APPROVED"),
                "revision": sum(1 for x in deliverables if x["approval_status"] == "REVISION_REQUESTED"),
                "rejected": sum(1 for x in deliverables if x["approval_status"] == "REJECTED"),
                "published": sum(1 for x in deliverables if x["publish_status"] in ("PUBLISHED", "READY_DISPATCHED")),
            }
            return deal

    def list_deals(self) -> list[dict[str, Any]]:
        with self.connect() as conn:
            rows = conn.execute("SELECT * FROM deals ORDER BY created_at DESC").fetchall()
            result = []
            for row in rows:
                deal = self._hydrate_deal(row)
                deliverables = self.list_deliverables(deal["id"])
                deal["counts"] = {
                    "total": len(deliverables),
                    "pending": sum(1 for x in deliverables if x["approval_status"] == "PENDING_CEO"),
                    "approved": sum(1 for x in deliverables if x["approval_status"] == "APPROVED"),
                    "revision": sum(1 for x in deliverables if x["approval_status"] == "REVISION_REQUESTED"),
                    "rejected": sum(1 for x in deliverables if x["approval_status"] == "REJECTED"),
                    "published": sum(1 for x in deliverables if x["publish_status"] in ("PUBLISHED", "READY_DISPATCHED")),
                }
                result.append(deal)
            return result

    def update_deal_fields(self, deal_id: str, **fields: Any) -> dict[str, Any] | None:
        if not fields:
            return self.get_deal(deal_id)
        mapped: dict[str, Any] = {}
        for k, v in fields.items():
            if k == "platforms":
                mapped["platforms_json"] = json.dumps(v)
            elif k == "strategy":
                mapped["strategy_json"] = json.dumps(v)
            else:
                mapped[k] = v
        mapped["updated_at"] = utc_now()
        set_clause = ", ".join(f"{col} = :{col}" for col in mapped)
        mapped["deal_id"] = deal_id
        with self.connect() as conn:
            conn.execute(f"UPDATE deals SET {set_clause} WHERE id = :deal_id", mapped)
        return self.get_deal(deal_id)

    # ---- Deliverables ----

    def _hydrate_deliverable(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        d["hashtags"] = json.loads(d.pop("hashtags_json") or "[]")
        d["metadata"] = json.loads(d.pop("metadata_json") or "{}")
        d["publish_result"] = json.loads(d.pop("publish_result_json") or "{}")
        if d["media_path"]:
            filename = Path(d["media_path"]).name
            d["media_url"] = f"/media/videos/{filename}"
        else:
            d["media_url"] = ""
        return d

    def create_deliverable(self, deal_id: str, item: dict[str, Any]) -> dict[str, Any]:
        now = utc_now()
        deliv_id = new_id("dlv")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO deliverables (
                    id, deal_id, agent_role, kind, platform, title, body,
                    hashtags_json, metadata_json, media_path, version,
                    approval_status, ceo_feedback, publish_status,
                    publish_result_json, scheduled_for, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'PENDING_CEO', '', 'LOCKED', '{}', ?, ?, ?)
                """,
                (
                    deliv_id,
                    deal_id,
                    item["agent_role"],
                    item["kind"],
                    item["platform"],
                    item["title"],
                    item["body"],
                    json.dumps(item.get("hashtags", [])),
                    json.dumps(item.get("metadata", {})),
                    item.get("media_path", ""),
                    item.get("scheduled_for", ""),
                    now,
                    now,
                ),
            )
        return self.get_deliverable(deliv_id)  # type: ignore[return-value]

    def get_deliverable(self, deliverable_id: str) -> dict[str, Any] | None:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM deliverables WHERE id = ?", (deliverable_id,)).fetchone()
            return self._hydrate_deliverable(row) if row else None

    def list_deliverables(self, deal_id: str | None = None) -> list[dict[str, Any]]:
        with self.connect() as conn:
            if deal_id:
                rows = conn.execute(
                    "SELECT * FROM deliverables WHERE deal_id = ? ORDER BY created_at ASC",
                    (deal_id,),
                ).fetchall()
            else:
                rows = conn.execute("SELECT * FROM deliverables ORDER BY updated_at DESC").fetchall()
            return [self._hydrate_deliverable(r) for r in rows]

    def update_deliverable(self, deliverable_id: str, **fields: Any) -> dict[str, Any] | None:
        mapped: dict[str, Any] = {}
        for k, v in fields.items():
            if k == "hashtags":
                mapped["hashtags_json"] = json.dumps(v)
            elif k == "metadata":
                mapped["metadata_json"] = json.dumps(v)
            elif k == "publish_result":
                mapped["publish_result_json"] = json.dumps(v)
            else:
                mapped[k] = v
        mapped["updated_at"] = utc_now()
        set_clause = ", ".join(f"{col} = :{col}" for col in mapped)
        mapped["id"] = deliverable_id
        with self.connect() as conn:
            conn.execute(f"UPDATE deliverables SET {set_clause} WHERE id = :id", mapped)
        return self.get_deliverable(deliverable_id)

    def clear_deal_deliverables(self, deal_id: str) -> None:
        with self.connect() as conn:
            conn.execute("DELETE FROM deliverables WHERE deal_id = ?", (deal_id,))
