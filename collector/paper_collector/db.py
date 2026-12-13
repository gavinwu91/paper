"""MySQL 连接与建表脚本执行。"""
from __future__ import annotations

import re
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import pymysql
from pymysql.cursors import DictCursor

from .config import SQL_DIR, Settings


def connect(s: Settings, database: str | None = "__default__") -> pymysql.Connection:
    return pymysql.connect(
        host=s.db_host,
        port=s.db_port,
        user=s.db_user,
        password=s.db_password,
        database=s.db_name if database == "__default__" else database,
        charset="utf8mb4",
        cursorclass=DictCursor,
        autocommit=False,
    )


@contextmanager
def session(s: Settings) -> Iterator[pymysql.Connection]:
    conn = connect(s)
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def split_sql(script: str) -> list[str]:
    """与 Spring 一致：去掉 -- 注释后按分号切分（crm.sql 约定注释里不出现分号）。"""
    lines = [re.sub(r"--.*$", "", line) if line.lstrip().startswith("--") else line
             for line in script.splitlines()]
    return [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]


def init_db(s: Settings) -> list[str]:
    """建库（如不存在），然后依次执行 backend 的 schema.sql 和 crm.sql。可重复执行。"""
    conn = connect(s, database=None)
    try:
        with conn.cursor() as cur:
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{s.db_name}` DEFAULT CHARSET utf8mb4")
        conn.commit()
    finally:
        conn.close()

    executed = []
    with session(s) as conn, conn.cursor() as cur:
        for name in ("schema.sql", "crm.sql"):
            for stmt in split_sql(Path(SQL_DIR, name).read_text(encoding="utf-8")):
                cur.execute(stmt)
            executed.append(name)
    return executed
