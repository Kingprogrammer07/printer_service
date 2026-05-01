from contextlib import asynccontextmanager
from datetime import datetime, timezone
from math import ceil
from typing import Any, AsyncIterator

import aiosqlite

from app.core.database import Database
from app.repositories.base import BaseRepository


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def row_to_dict(row: aiosqlite.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    return dict(row)


class JobRepository(BaseRepository):
    def __init__(self, database: Database):
        self.database = database

    @asynccontextmanager
    async def _connect(self) -> AsyncIterator[aiosqlite.Connection]:
        async for db in self.database.connect():
            yield db

    async def create(self, data: dict[str, Any]) -> dict[str, Any]:
        order_number = data["order_number"]
        user_code = data["user_code"]
        pdf_url = str(data["pdf_url"])
        async with self._connect() as db:
            cursor = await db.execute(
                """
                INSERT OR IGNORE INTO print_jobs (order_number, user_code, pdf_url)
                VALUES (?, ?, ?)
                """,
                (order_number, user_code, pdf_url),
            )
            created = cursor.rowcount == 1
            await db.commit()
            row = await self._get_by_order_user(db, order_number, user_code)
            result = row_to_dict(row)
            if result is None:
                raise RuntimeError("Job insert/select failed")
            result["_created"] = created
            return result

    async def get_by_id(self, id: int) -> dict[str, Any] | None:
        async with self._connect() as db:
            row = await self._get_by_id(db, id)
            return row_to_dict(row)

    async def get_pending_for_download(self, limit: int = 5) -> list[dict[str, Any]]:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                SELECT * FROM print_jobs
                WHERE status = 'PENDING'
                ORDER BY created_at ASC, id ASC
                LIMIT ?
                """,
                (limit,),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_failed_ready_for_retry(self) -> list[dict[str, Any]]:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                SELECT * FROM print_jobs
                WHERE status = 'FAILED'
                  AND next_retry_at IS NOT NULL
                  AND next_retry_at <= ?
                ORDER BY next_retry_at ASC, id ASC
                """,
                (utc_now(),),
            )
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]

    async def get_downloaded_for_print(self) -> dict[str, Any] | None:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                SELECT * FROM print_jobs
                WHERE status IN ('DOWNLOADED', 'QUEUED')
                ORDER BY created_at ASC, id ASC
                LIMIT 1
                """
            )
            return row_to_dict(await cursor.fetchone())

    async def update_status(self, id: int, status: str, **kwargs: Any) -> dict[str, Any] | None:
        data = dict(kwargs)
        data["status"] = status
        data["updated_at"] = utc_now()
        return await self.update_fields(id, **data)

    async def update_fields(self, id: int, **kwargs: Any) -> dict[str, Any] | None:
        allowed = {
            "status",
            "retry_count",
            "next_retry_at",
            "error_message",
            "file_path",
            "file_size_bytes",
            "updated_at",
            "downloaded_at",
            "printed_at",
        }
        fields = {key: value for key, value in kwargs.items() if key in allowed}
        if "updated_at" not in fields:
            fields["updated_at"] = utc_now()
        if not fields:
            return await self.get_by_id(id)

        assignments = ", ".join(f"{field} = ?" for field in fields)
        values = list(fields.values()) + [id]
        async with self._connect() as db:
            await db.execute(f"UPDATE print_jobs SET {assignments} WHERE id = ?", values)
            await db.commit()
            return row_to_dict(await self._get_by_id(db, id))

    async def get_paginated(
        self,
        page: int,
        limit: int,
        status: str | None = None,
        order_number: str | None = None,
        user_code: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
    ) -> dict[str, Any]:
        page = max(page, 1)
        limit = min(max(limit, 1), 100)
        offset = (page - 1) * limit
        clauses: list[str] = []
        params: list[Any] = []

        if status:
            clauses.append("status = ?")
            params.append(status)
        if order_number:
            clauses.append("order_number = ?")
            params.append(order_number)
        if user_code:
            clauses.append("user_code = ?")
            params.append(user_code)
        if date_from:
            clauses.append("date(created_at) >= date(?)")
            params.append(date_from)
        if date_to:
            clauses.append("date(created_at) <= date(?)")
            params.append(date_to)

        where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        async with self._connect() as db:
            count_cursor = await db.execute(f"SELECT COUNT(*) AS total FROM print_jobs {where}", params)
            total = int((await count_cursor.fetchone())["total"])
            cursor = await db.execute(
                f"""
                SELECT * FROM print_jobs
                {where}
                ORDER BY created_at DESC, id DESC
                LIMIT ? OFFSET ?
                """,
                params + [limit, offset],
            )
            rows = await cursor.fetchall()

        return {
            "items": [dict(row) for row in rows],
            "total": total,
            "page": page,
            "limit": limit,
            "total_pages": ceil(total / limit) if total else 0,
        }

    async def get_stats(self) -> dict[str, Any]:
        async with self._connect() as db:
            total_cursor = await db.execute("SELECT COUNT(*) AS total FROM print_jobs")
            total = int((await total_cursor.fetchone())["total"])

            status_cursor = await db.execute(
                "SELECT status, COUNT(*) AS count FROM print_jobs GROUP BY status"
            )
            by_status = {row["status"]: int(row["count"]) for row in await status_cursor.fetchall()}

            printed_cursor = await db.execute(
                """
                SELECT COUNT(*) AS count FROM print_jobs
                WHERE status = 'PRINTED' AND date(printed_at) = date('now')
                """
            )
            today_printed = int((await printed_cursor.fetchone())["count"])

            failed_cursor = await db.execute(
                """
                SELECT COUNT(*) AS count FROM print_jobs
                WHERE status IN ('FAILED', 'FAILED_PERM') AND date(updated_at) = date('now')
                """
            )
            today_failed = int((await failed_cursor.fetchone())["count"])

            queue_cursor = await db.execute(
                """
                SELECT COUNT(*) AS count FROM print_jobs
                WHERE status IN ('QUEUED', 'DOWNLOADED')
                """
            )
            queue_depth = int((await queue_cursor.fetchone())["count"])

        return {
            "total": total,
            "by_status": by_status,
            "today_printed": today_printed,
            "today_failed": today_failed,
            "queue_depth": queue_depth,
        }

    async def mark_stale_jobs_pending(self) -> None:
        async with self._connect() as db:
            await db.execute(
                """
                UPDATE print_jobs
                SET status = 'PENDING', updated_at = ?, error_message = NULL
                WHERE status = 'DOWNLOADING'
                """,
                (utc_now(),),
            )
            await db.execute(
                """
                UPDATE print_jobs
                SET status = 'QUEUED', updated_at = ?
                WHERE status = 'PRINTING'
                """,
                (utc_now(),),
            )
            await db.commit()

    async def requeue_printer_offline_jobs(self) -> int:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                UPDATE print_jobs
                SET status = 'QUEUED', updated_at = ?
                WHERE status = 'PRINTER_OFFLINE'
                """,
                (utc_now(),),
            )
            await db.commit()
            return cursor.rowcount

    async def pause_printing_jobs(self) -> int:
        async with self._connect() as db:
            cursor = await db.execute(
                """
                UPDATE print_jobs
                SET status = 'PRINTER_OFFLINE', updated_at = ?
                WHERE status = 'PRINTING'
                """,
                (utc_now(),),
            )
            await db.commit()
            return cursor.rowcount

    async def _get_by_id(self, db: aiosqlite.Connection, id: int) -> aiosqlite.Row | None:
        cursor = await db.execute("SELECT * FROM print_jobs WHERE id = ?", (id,))
        return await cursor.fetchone()

    async def _get_by_order_user(
        self, db: aiosqlite.Connection, order_number: str, user_code: str
    ) -> aiosqlite.Row | None:
        cursor = await db.execute(
            "SELECT * FROM print_jobs WHERE order_number = ? AND user_code = ?",
            (order_number, user_code),
        )
        return await cursor.fetchone()

