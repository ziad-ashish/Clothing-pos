"""
اتصال قاعدة البيانات — SQLite مع WAL و Foreign Keys
"""
import sqlite3
import threading
from pathlib import Path

DB_PATH = Path(__file__).parent.parent.parent / "data" / "pos.db"
SCHEMA_PATH = Path(__file__).parent / "schema.sql"

_local = threading.local()


def get_connection() -> sqlite3.Connection:
    """
    إرجاع connection خاص بالـ thread الحالي.
    يُنشأ مرة واحدة لكل thread ويُعاد استخدامه.
    """
    if not hasattr(_local, "conn") or _local.conn is None:
        _local.conn = _create_connection()
    return _local.conn


def _create_connection() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(DB_PATH), check_same_thread=False, timeout=60)
    conn.row_factory = sqlite3.Row
    
    # ─── إعدادات SQLite للأداء العالي ──────────────────────────
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")       # تحسين الكتابة والقراءة المتزامنة
    conn.execute("PRAGMA synchronous = NORMAL")   # توازن بين الأمان والسرعة
    conn.execute("PRAGMA cache_size = -64000")    # زيادة الذاكرة المؤقتة لـ 64 ميجا
    conn.execute("PRAGMA temp_store = MEMORY")     # تخزين الملفات المؤقتة في الرام
    conn.execute("PRAGMA mmap_size = 30000000000") # استخدام Memory Mapping إذا أمكن
    conn.execute("PRAGMA busy_timeout = 5000")     # انتظار 5 ثواني عند قفل الملف قبل الخطأ
    
    return conn


def init_db():
    """تهيئة قاعدة البيانات وتشغيل الـ schema"""
    conn = _create_connection()
    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    # نفذ كل statement منفصلاً (executescript يعطّل FK)
    statements = [s.strip() for s in schema.split(";") if s.strip()]
    with conn:
        for stmt in statements:
            try:
                conn.execute(stmt)
            except sqlite3.Error as e:
                # تجاهل "already exists" errors
                if "already exists" not in str(e):
                    raise
    conn.commit()
    _local.conn = conn


def close_connection():
    if hasattr(_local, "conn") and _local.conn:
        _local.conn.close()
        _local.conn = None


class DB:
    """Context manager للـ transactions"""

    def __init__(self):
        self.conn = get_connection()

    def __enter__(self):
        return self.conn

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.conn.rollback()
            return False
        self.conn.commit()
        return False

    @staticmethod
    def row_to_dict(row: sqlite3.Row) -> dict:
        return dict(row) if row else {}

    @staticmethod
    def rows_to_list(rows) -> list[dict]:
        return [dict(r) for r in rows]
