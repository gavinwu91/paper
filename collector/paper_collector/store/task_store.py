"""collect_task 读写：网格任务的排队、断点、拆分。"""
from __future__ import annotations

import pymysql

from ..amap.grid import Cell


class TaskStore:
    def __init__(self, conn: pymysql.Connection):
        self.conn = conn

    def has_plan(self, source: str, category: str, region: str) -> bool:
        with self.conn.cursor() as cur:
            cur.execute("SELECT 1 FROM collect_task WHERE source=%s AND category=%s AND region=%s"
                        " AND depth=0 LIMIT 1", (source, category, region))
            return cur.fetchone() is not None

    def add_cells(self, source: str, category: str, type_code: str, keywords: str | None,
                  region: str | None, cells: list[Cell], parent_id: int | None = None,
                  depth: int = 0) -> int:
        with self.conn.cursor() as cur:
            return cur.executemany(
                "INSERT INTO collect_task (source, category, type_code, keywords, region, parent_id,"
                " depth, min_lng, min_lat, max_lng, max_lat) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                [(source, category, type_code, keywords or None, region, parent_id, depth,
                  c.min_lng, c.min_lat, c.max_lng, c.max_lat) for c in cells])

    def next_task(self, source: str, category: str | None = None,
                  retry_failed: bool = False, exclude: set[int] | None = None) -> dict | None:
        """先续采中断的 running 任务，再取 pending。"""
        statuses = ["running", "pending"] + (["failed"] if retry_failed else [])
        sql = (f"SELECT * FROM collect_task WHERE source=%s AND status IN ({','.join(['%s'] * len(statuses))})")
        params: list = [source, *statuses]
        if category:
            sql += " AND category=%s"
            params.append(category)
        if exclude:
            sql += f" AND id NOT IN ({','.join(['%s'] * len(exclude))})"
            params.extend(exclude)
        sql += " ORDER BY FIELD(status,'running','pending','failed'), id LIMIT 1"
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def mark_running(self, task_id: int) -> None:
        self._update(task_id, status="running", error=None)

    def page_done(self, task_id: int, page: int, result_count: int | None) -> None:
        self._update(task_id, page_done=page, result_count=result_count)

    def mark_done(self, task_id: int, note: str | None = None) -> None:
        self._update(task_id, status="done", error=note)

    def mark_failed(self, task_id: int, error: str) -> None:
        self._update(task_id, status="failed", error=error[:500])

    def split(self, task: dict, children: list[Cell], result_count: int | None) -> None:
        self.add_cells(task["source"], task["category"], task["type_code"], task["keywords"],
                       task["region"], children, parent_id=task["id"], depth=task["depth"] + 1)
        self._update(task["id"], status="split", result_count=result_count)

    def status_counts(self) -> list[dict]:
        with self.conn.cursor() as cur:
            cur.execute("SELECT source, category, region, status, COUNT(*) n FROM collect_task"
                        " GROUP BY source, category, region, status ORDER BY source, category, region, status")
            return cur.fetchall()

    def _update(self, task_id: int, **values) -> None:
        sets = ", ".join(f"{k}=%s" for k in values)
        with self.conn.cursor() as cur:
            cur.execute(f"UPDATE collect_task SET {sets} WHERE id=%s", [*values.values(), task_id])
