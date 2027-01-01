"""
مسارات لوحة التحكم (Dashboard)
"""
from fastapi import APIRouter, Depends
from datetime import date, timedelta
from app.db.database import get_connection
from app.core.security import get_current_user

router = APIRouter(prefix="/dashboard", tags=["dashboard"])

@router.get("/stats")
def get_stats(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    today = date.today().strftime("%Y-%m-%d")
    
    # مبيعات اليوم
    today_sales = conn.execute(
        "SELECT SUM(total_amount) as total FROM invoices WHERE date(created_at) = ? AND status = 'completed'",
        (today,)
    ).fetchone()["total"] or 0
    
    # عدد الفواتير اليوم
    today_invoices = conn.execute(
        "SELECT COUNT(*) as count FROM invoices WHERE date(created_at) = ? AND status = 'completed'",
        (today,)
    ).fetchone()["count"] or 0
    
    # المنتجات منخفضة المخزون (أقل من 5 قطع)
    low_stock = conn.execute(
        """
        SELECT p.name, v.size, v.color, v.stock_qty 
        FROM variants v 
        JOIN products p ON v.product_id = p.id 
        WHERE v.stock_qty <= 5 AND v.is_active = 1 AND p.is_active = 1
        LIMIT 5
        """
    ).fetchall()
    
    # أفضل 5 منتجات مبيعا في آخر 30 يوم
    top_products = conn.execute(
        """
        SELECT p.name, SUM(ii.qty) as total_qty
        FROM invoice_items ii
        JOIN variants v ON ii.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        JOIN invoices i ON ii.invoice_id = i.id
        WHERE i.status = 'completed' AND i.created_at >= ?
        GROUP BY p.id
        ORDER BY total_qty DESC
        LIMIT 5
        """,
        ((date.today() - timedelta(days=30)).strftime("%Y-%m-%d"),)
    ).fetchall()

    return {
        "today_sales": today_sales,
        "today_invoices": today_invoices,
        "low_stock": [dict(r) for r in low_stock],
        "top_products": [dict(r) for r in top_products]
    }
