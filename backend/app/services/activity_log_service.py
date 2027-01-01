"""
خدمة سجل النشاط — تسجيل العمليات الحساسة
"""
import json
from app.db.database import get_connection


def log_activity(
    user_id: int,
    action: str,
    entity_type: str | None = None,
    entity_id: int | None = None,
    details: dict | None = None,
    branch_id: int = 1,
    ip_address: str | None = None,
):
    """
    تسجيل عملية في سجل النشاط.
    Actions: sale, cancel_invoice, discount_override, return, exchange,
             price_change, stock_adjustment, login, logout, settings_change
    """
    conn = get_connection()
    details_json = json.dumps(details, ensure_ascii=False) if details else None
    conn.execute(
        """
        INSERT INTO activity_log
            (branch_id, user_id, action, entity_type, entity_id, details, ip_address)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (branch_id, user_id, action, entity_type, entity_id, details_json, ip_address),
    )
    # لا commit هنا — يُعمل ضمن الـ transaction الخارجي أو مستقل
