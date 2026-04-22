from __future__ import annotations

from repositories.postgres import connect


def check_db() -> bool:
    try:
        with connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1 AS ok")
                row = cur.fetchone()
                return bool(row and row["ok"] == 1)
    except Exception:
        return False

