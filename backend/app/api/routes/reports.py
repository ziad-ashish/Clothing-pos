"""
مسارات التقارير — للمالك فقط
"""
from typing import Optional
from fastapi import APIRouter, Depends
from app.db.database import get_connection
from app.core.security import require_owner

router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/sales-daily")
def daily_sales(date: str, owner: dict = Depends(require_owner)):
    """مبيعات يوم محدد — بصيغة YYYY-MM-DD"""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            inv.invoice_number,
            inv.total_amount,
            inv.discount_amount,
            inv.status,
            inv.created_at,
            u.full_name as cashier,
            SUM((ii.unit_price - ii.unit_cost) * ii.qty) as profit
        FROM invoices inv
        JOIN users u ON inv.user_id = u.id
        JOIN invoice_items ii ON inv.id = ii.invoice_id
        WHERE DATE(inv.created_at) = ? AND inv.status != 'cancelled'
        GROUP BY inv.id
        ORDER BY inv.created_at
        """,
        (date,),
    ).fetchall()

    summary = conn.execute(
        """
        SELECT
            COUNT(*) as invoice_count,
            COALESCE(SUM(total_amount), 0) as total_sales,
            COALESCE(SUM(discount_amount), 0) as total_discounts
        FROM invoices
        WHERE DATE(created_at) = ? AND status != 'cancelled'
        """,
        (date,),
    ).fetchone()

    profit = conn.execute(
        """
        SELECT COALESCE(SUM((ii.unit_price - ii.unit_cost) * ii.qty), 0) as profit
        FROM invoice_items ii
        JOIN invoices inv ON ii.invoice_id = inv.id
        WHERE DATE(inv.created_at) = ? AND inv.status != 'cancelled'
        """,
        (date,),
    ).fetchone()["profit"]

    # جلب المصروفات لنفس اليوم
    expenses = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) as total FROM expenses WHERE DATE(created_at) = ?",
        (date,)
    ).fetchone()["total"]

    return {
        "date": date,
        "invoices": [dict(r) for r in rows],
        "summary": {
            **dict(summary),
            "total_expenses": expenses,
            "net_profit": profit - expenses,
        },
    }


@router.get("/sales-monthly")
def monthly_sales(year: int, month: int, owner: dict = Depends(require_owner)):
    """مبيعات شهر كامل"""
    conn = get_connection()
    period = f"{year:04d}-{month:02d}"

    rows = conn.execute(
        """
        SELECT
            DATE(created_at) as day,
            COUNT(*) as invoice_count,
            SUM(total_amount) as total_sales,
            SUM(discount_amount) as total_discounts
        FROM invoices
        WHERE strftime('%Y-%m', created_at) = ? AND status != 'cancelled'
        GROUP BY DATE(created_at)
        ORDER BY day
        """,
        (period,),
    ).fetchall()

    profit = conn.execute(
        """
        SELECT COALESCE(SUM((ii.unit_price - ii.unit_cost) * ii.qty), 0) as profit
        FROM invoice_items ii
        JOIN invoices inv ON ii.invoice_id = inv.id
        WHERE strftime('%Y-%m', inv.created_at) = ? AND inv.status != 'cancelled'
        """,
        (period,),
    ).fetchone()["profit"]

    return {
        "year": year,
        "month": month,
        "daily_breakdown": [dict(r) for r in rows],
        "net_profit": profit,
    }


@router.get("/top-selling")
def top_selling(
    limit: int = 20,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    owner: dict = Depends(require_owner),
):
    conn = get_connection()
    sql = """
        SELECT
            p.name as product_name,
            v.size, v.color, v.barcode,
            SUM(ii.qty) as total_qty,
            SUM(ii.line_total) as total_revenue,
            SUM((ii.unit_price - ii.unit_cost) * ii.qty) as total_profit
        FROM invoice_items ii
        JOIN variants v ON ii.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        JOIN invoices inv ON ii.invoice_id = inv.id
        WHERE inv.status != 'cancelled'
    """
    params = []
    if date_from:
        sql += " AND DATE(inv.created_at) >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND DATE(inv.created_at) <= ?"
        params.append(date_to)
    sql += " GROUP BY ii.variant_id ORDER BY total_qty DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/slow-moving")
def slow_moving(days: int = 30, owner: dict = Depends(require_owner)):
    """البضاعة الراكدة — لم تُباع خلال X يوم"""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT
            p.name as product_name,
            v.size, v.color, v.barcode,
            v.stock_qty,
            v.sell_price,
            v.stock_qty * v.sell_price as stock_value,
            MAX(sm.created_at) as last_sale_date
        FROM variants v
        JOIN products p ON v.product_id = p.id
        LEFT JOIN stock_movements sm ON sm.variant_id = v.id AND sm.movement_type = 'sale'
        WHERE v.is_active = 1 AND p.is_active = 1 AND v.stock_qty > 0
        GROUP BY v.id
        HAVING last_sale_date IS NULL
           OR julianday('now') - julianday(last_sale_date) > ?
        ORDER BY v.stock_qty DESC
        """,
        (days,),
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("/inventory-value")
def inventory_value(owner: dict = Depends(require_owner)):
    """قيمة المخزون الحالي"""
    conn = get_connection()
    summary = conn.execute(
        """
        SELECT
            COUNT(DISTINCT p.id) as product_count,
            COUNT(v.id) as variant_count,
            SUM(v.stock_qty) as total_units,
            SUM(v.stock_qty * v.buy_price) as total_cost_value,
            SUM(v.stock_qty * v.sell_price) as total_sell_value
        FROM variants v
        JOIN products p ON v.product_id = p.id
        WHERE v.is_active = 1 AND p.is_active = 1
        """
    ).fetchone()

    by_category = conn.execute(
        """
        SELECT
            COALESCE(c.name, 'بدون قسم') as category,
            SUM(v.stock_qty) as units,
            SUM(v.stock_qty * v.sell_price) as sell_value
        FROM variants v
        JOIN products p ON v.product_id = p.id
        LEFT JOIN categories c ON p.category_id = c.id
        WHERE v.is_active = 1 AND p.is_active = 1
        GROUP BY p.category_id
        ORDER BY sell_value DESC
        """
    ).fetchall()

    return {
        "summary": dict(summary),
        "by_category": [dict(r) for r in by_category],
    }


@router.get("/worker-performance")
def worker_performance(
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    owner: dict = Depends(require_owner),
):
    """أداء كل عامل: مبيعات وخصومات ومرتجعات"""
    conn = get_connection()
    sql = """
        SELECT
            u.id as user_id,
            u.full_name,
            u.role,
            COUNT(DISTINCT inv.id) as invoice_count,
            COALESCE(SUM(inv.total_amount), 0) as total_sales,
            COALESCE(SUM(inv.discount_amount), 0) as total_discounts
        FROM users u
        LEFT JOIN invoices inv ON inv.user_id = u.id AND inv.status != 'cancelled'
        WHERE u.is_active = 1
    """
    params = []
    if date_from:
        sql += " AND (inv.id IS NULL OR DATE(inv.created_at) >= ?)"
        params.append(date_from)
    if date_to:
        sql += " AND (inv.id IS NULL OR DATE(inv.created_at) <= ?)"
        params.append(date_to)
    sql += " GROUP BY u.id ORDER BY total_sales DESC"

    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/returns-summary")
def returns_summary(
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    owner: dict = Depends(require_owner),
):
    conn = get_connection()
    sql = """
        SELECT
            r.return_type,
            COUNT(*) as count,
            COALESCE(SUM(r.total_refund), 0) as total_refund,
            u.full_name as processed_by
        FROM returns r
        JOIN users u ON r.user_id = u.id
        WHERE 1=1
    """
    params = []
    if date_from:
        sql += " AND DATE(r.created_at) >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND DATE(r.created_at) <= ?"
        params.append(date_to)
    sql += " GROUP BY r.return_type, r.user_id ORDER BY r.created_at DESC"

    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


@router.get("/activity-log")
def activity_log(
    limit: int = 200,
    user_id: Optional[int] = None,
    action: Optional[str] = None,
    owner: dict = Depends(require_owner),
):
    conn = get_connection()
    sql = """
        SELECT al.*, u.full_name as user_name
        FROM activity_log al
        JOIN users u ON al.user_id = u.id
        WHERE 1=1
    """
    params = []
    if user_id:
        sql += " AND al.user_id = ?"
        params.append(user_id)
    if action:
        sql += " AND al.action = ?"
        params.append(action)
    sql += " ORDER BY al.created_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]
