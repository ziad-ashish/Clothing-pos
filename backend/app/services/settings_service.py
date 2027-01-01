"""
خدمة الإعدادات — قراءة وكتابة إعدادات النظام
"""
from app.db.database import get_connection


def get_setting(key: str, default: str = "") -> str:
    conn = get_connection()
    row = conn.execute(
        "SELECT value FROM settings WHERE key = ?", (key,)
    ).fetchone()
    return row["value"] if row else default


def get_setting_int(key: str, default: int = 0) -> int:
    val = get_setting(key, str(default))
    try:
        return int(val)
    except (ValueError, TypeError):
        return default


def get_setting_float(key: str, default: float = 0.0) -> float:
    val = get_setting(key, str(default))
    try:
        return float(val)
    except (ValueError, TypeError):
        return default


def get_setting_bool(key: str, default: bool = False) -> bool:
    return get_setting_int(key, 1 if default else 0) != 0


def set_setting(key: str, value: str, user_id: int | None = None):
    conn = get_connection()
    conn.execute(
        """
        INSERT INTO settings (key, value, updated_by, updated_at)
        VALUES (?, ?, ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        ON CONFLICT(key) DO UPDATE SET
            value = excluded.value,
            updated_by = excluded.updated_by,
            updated_at = excluded.updated_at
        """,
        (key, str(value), user_id),
    )
    conn.commit()


def get_all_settings() -> dict:
    conn = get_connection()
    rows = conn.execute("SELECT key, value, description FROM settings").fetchall()
    return {r["key"]: {"value": r["value"], "description": r["description"]} for r in rows}
