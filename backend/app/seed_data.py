"""仅确保开发环境有一个默认激活码，不再注入任何演示假岗位或假公告。"""
from datetime import datetime, timedelta
from app.database import db_session


def seed_if_empty():
    with db_session() as conn:
        has_code = conn.execute("SELECT COUNT(*) AS cnt FROM access_codes").fetchone()["cnt"]
        if has_code == 0:
            exp = (datetime.now() + timedelta(days=365)).strftime("%Y-%m-%d %H:%M:%S")
            conn.execute(
                "INSERT INTO access_codes (code, note, max_devices, expires_at, is_active) VALUES (?, ?, ?, ?, 1)",
                ("KG-DEMO-2026", "默认体验激活码（上线前可在后台停用）", 10, exp),
            )
