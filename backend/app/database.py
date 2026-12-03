import os
import sqlite3
from contextlib import contextmanager
from app.config import DB_PATH


def get_connection() -> sqlite3.Connection:
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


@contextmanager
def db_session():
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    with db_session() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS access_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                note TEXT DEFAULT '',
                max_devices INTEGER NOT NULL DEFAULT 2,
                expires_at TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS code_devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code_id INTEGER NOT NULL,
                device_id TEXT NOT NULL,
                user_agent TEXT DEFAULT '',
                last_seen_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
                UNIQUE(code_id, device_id),
                FOREIGN KEY (code_id) REFERENCES access_codes(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS announcements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                region_code TEXT NOT NULL,
                region_name TEXT NOT NULL,
                exam_year INTEGER NOT NULL,
                exam_type TEXT NOT NULL DEFAULT '省考',
                title TEXT NOT NULL,
                source_url TEXT DEFAULT '',
                apply_start TEXT DEFAULT '',
                apply_end TEXT DEFAULT '',
                exam_date TEXT DEFAULT '',
                total_recruit INTEGER DEFAULT 0,
                status TEXT NOT NULL DEFAULT '报名中',
                published_at TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE TABLE IF NOT EXISTS positions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                region_code TEXT NOT NULL,
                region_name TEXT NOT NULL,
                city TEXT DEFAULT '',
                exam_year INTEGER NOT NULL,
                exam_type TEXT NOT NULL DEFAULT '省考',
                department TEXT NOT NULL,
                position_name TEXT NOT NULL,
                position_code TEXT DEFAULT '',
                area_code TEXT DEFAULT '',
                unit_code TEXT DEFAULT '',
                exam_category TEXT DEFAULT '',
                recruit_count INTEGER NOT NULL DEFAULT 1,
                education TEXT DEFAULT '本科及以上',
                degree TEXT DEFAULT '不限',
                major_raw TEXT DEFAULT '不限',
                political_status TEXT DEFAULT '不限',
                fresh_grad_req TEXT DEFAULT '不限',
                work_exp_req TEXT DEFAULT '不限',
                hukou_req TEXT DEFAULT '不限',
                gender_req TEXT DEFAULT '不限',
                remark TEXT DEFAULT '',
                extracted_flags TEXT DEFAULT '[]',
                source_batch TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );

            CREATE INDEX IF NOT EXISTS idx_positions_region ON positions(region_code, exam_year);
            CREATE INDEX IF NOT EXISTS idx_positions_city ON positions(city);
            CREATE INDEX IF NOT EXISTS idx_positions_dept ON positions(department);
            CREATE INDEX IF NOT EXISTS idx_announcements_region ON announcements(region_code, exam_year);

            CREATE TABLE IF NOT EXISTS scrape_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                region_code TEXT NOT NULL,
                region_name TEXT NOT NULL,
                source_name TEXT NOT NULL,
                source_url TEXT NOT NULL,
                status TEXT NOT NULL,
                found_count INTEGER NOT NULL DEFAULT 0,
                inserted_count INTEGER NOT NULL DEFAULT 0,
                message TEXT DEFAULT '',
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            CREATE INDEX IF NOT EXISTS idx_scrape_logs_region ON scrape_logs(region_code, id DESC);
            """
        )
        # 兼容已有旧数据库的平滑列迁移
        existing_cols = {
            r["name"] for r in conn.execute("PRAGMA table_info(positions)").fetchall()
        }
        for col, ddl in (
            ("area_code", "TEXT DEFAULT ''"),
            ("unit_code", "TEXT DEFAULT ''"),
            ("exam_category", "TEXT DEFAULT ''"),
        ):
            if col not in existing_cols:
                conn.execute(f"ALTER TABLE positions ADD COLUMN {col} {ddl}")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_positions_region_city ON positions(region_code, city)")
