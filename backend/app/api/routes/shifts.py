"""
مسارات الورديات والخزنة والمصروفات
"""
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db.database import get_connection, DB
from app.core.security import get_current_user, require_owner
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/shifts", tags=["shifts"])


class OpenShiftRequest(BaseModel):
    opening_cash: int = 0   # قروش


class ExpenseRequest(BaseModel):
    amount: int
    description: str


class CloseShiftRequest(BaseModel):
    closing_cash_actual: int   # المبلغ الفعلي بالقروش
    notes: Optional[str] = None


# ─── Endpoints ────────────────────────────────────────────────

@router.post("/open", status_code=201)
def open_shift(req: OpenShiftRequest, user: dict = Depends(get_current_user)):
    conn = get_connection()
    open_shift_row = conn.execute(
        "SELECT id FROM shifts WHERE status = 'open' AND branch_id = 1 LIMIT 1"
    ).fetchone()

    if open_shift_row:
        raise HTTPException(status_code=409, detail="يوجد وردية مفتوحة بالفعل")

    with DB() as conn:
        cur = conn.execute(
            "INSERT INTO shifts (user_id, opening_cash) VALUES (?, ?)",
            (user["id"], req.opening_cash),
        )
        shift_id = cur.lastrowid
        log_activity(user_id=user["id"], action="open_shift",
                     entity_type="shift", entity_id=shift_id,
                     details={"opening_cash": req.opening_cash})

    return {"shift_id": shift_id, "message": "تم فتح الوردية"}


@router.get("/current")
def get_current_shift(user: dict = Depends(get_current_user)):
    conn = get_connection()
    row = conn.execute(
        """
        SELECT s.*, u.full_name as user_name
        FROM shifts s JOIN users u ON s.user_id = u.id
        WHERE s.status = 'open' AND s.branch_id = 1
        ORDER BY s.id DESC LIMIT 1
        """
    ).fetchone()
    if not row:
        return {"shift": None, "message": "لا توجد وردية مفتوحة"}
    return {"shift": dict(row)}


@router.post("/{shift_id}/expenses", status_code=201)
def add_expense(shift_id: int, req: ExpenseRequest, user: dict = Depends(get_current_user)):
    if req.amount <= 0:
        raise HTTPException(status_code=422, detail="المبلغ يجب أن يكون أكبر من صفر")
    if not req.description.strip():
        raise HTTPException(status_code=422, detail="وصف المصروف مطلوب")

    conn = get_connection()
    shift = conn.execute(
        "SELECT id, status FROM shifts WHERE id = ? AND branch_id = 1", (shift_id,)
    ).fetchone()
    if not shift:
        raise HTTPException(status_code=404, detail="الوردية غير موجودة")
    if shift["status"] != "open":
        raise HTTPException(status_code=409, detail="الوردية مغلقة")

    with DB() as conn:
        cur = conn.execute(
            "INSERT INTO expenses (shift_id, user_id, amount, description) VALUES (?, ?, ?, ?)",
            (shift_id, user["id"], req.amount, req.description.strip()),
        )

    return {"id": cur.lastrowid, "message": "تم تسجيل المصروف"}


@router.get("/{shift_id}/expenses")
def list_expenses(shift_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT e.*, u.full_name as user_name
        FROM expenses e JOIN users u ON e.user_id = u.id
        WHERE e.shift_id = ?
        ORDER BY e.created_at
        """,
        (shift_id,),
    ).fetchall()
    return [dict(r) for r in rows]


@router.post("/{shift_id}/close")
def close_shift(shift_id: int, req: CloseShiftRequest, owner: dict = Depends(require_owner)):
    conn = get_connection()
    shift = conn.execute(
        "SELECT * FROM shifts WHERE id = ? AND branch_id = 1", (shift_id,)
    ).fetchone()
    if not shift:
        raise HTTPException(status_code=404, detail="الوردية غير موجودة")
    if shift["status"] != "open":
        raise HTTPException(status_code=409, detail="الوردية مغلقة مسبقاً")

    # حساب المبيعات والمرتجعات والمصروفات
    totals = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN inv.status != 'cancelled' THEN inv.total_amount ELSE 0 END), 0) as total_sales,
            COALESCE(SUM(CASE WHEN inv.status = 'cancelled' THEN inv.total_amount ELSE 0 END), 0) as cancelled_sales
        FROM invoices inv WHERE inv.shift_id = ?
        """,
        (shift_id,),
    ).fetchone()

    cash_payments = conn.execute(
        """
        SELECT COALESCE(SUM(p.amount), 0) as total_cash
        FROM payments p
        JOIN invoices inv ON p.invoice_id = inv.id
        WHERE inv.shift_id = ? AND p.payment_type = 'cash' AND inv.status != 'cancelled'
        """,
        (shift_id,),
    ).fetchone()["total_cash"]

    returns_cash = conn.execute(
        """
        SELECT COALESCE(SUM(r.total_refund), 0) as total_returns
        FROM returns r
        JOIN invoices inv ON r.original_invoice_id = inv.id
        WHERE inv.shift_id = ?
        """,
        (shift_id,),
    ).fetchone()["total_returns"]

    total_expenses = conn.execute(
        "SELECT COALESCE(SUM(amount), 0) as tot FROM expenses WHERE shift_id = ?",
        (shift_id,),
    ).fetchone()["tot"]

    opening_cash = shift["opening_cash"]
    expected_cash = opening_cash + cash_payments - returns_cash - total_expenses
    difference = req.closing_cash_actual - expected_cash

    # الأرباح (للمالك فقط — لا تُرسَل للعامل)
    profit = conn.execute(
        """
        SELECT COALESCE(SUM((ii.unit_price - ii.unit_cost) * ii.qty), 0) as profit
        FROM invoice_items ii
        JOIN invoices inv ON ii.invoice_id = inv.id
        WHERE inv.shift_id = ? AND inv.status != 'cancelled'
        """,
        (shift_id,),
    ).fetchone()["profit"]

    with DB() as conn:
        conn.execute(
            """
            UPDATE shifts SET
                status = 'closed',
                closing_cash_actual = ?,
                closing_cash_expected = ?,
                cash_difference = ?,
                closed_at = strftime('%Y-%m-%dT%H:%M:%fZ','now'),
                notes = ?
            WHERE id = ?
            """,
            (req.closing_cash_actual, expected_cash, difference, req.notes, shift_id),
        )
        log_activity(
            user_id=owner["id"],
            action="close_shift",
            entity_type="shift",
            entity_id=shift_id,
            details={"expected": expected_cash, "actual": req.closing_cash_actual, "diff": difference},
        )

    return {
        "shift_id": shift_id,
        "total_sales": totals["total_sales"],
        "total_expenses": total_expenses,
        "total_returns": returns_cash,
        "opening_cash": opening_cash,
        "cash_payments": cash_payments,
        "expected_cash": expected_cash,
        "actual_cash": req.closing_cash_actual,
        "difference": difference,
        "net_profit": profit,   # للمالك فقط — الـ frontend يقرر ما يُعرض
        "message": "تم تقفيل الوردية بنجاح",
    }


@router.get("/{shift_id}/summary")
def shift_summary(shift_id: int, owner: dict = Depends(require_owner)):
    conn = get_connection()
    shift = conn.execute("SELECT * FROM shifts WHERE id = ?", (shift_id,)).fetchone()
    if not shift:
        raise HTTPException(status_code=404, detail="الوردية غير موجودة")

    invoices = conn.execute(
        "SELECT COUNT(*) as cnt, SUM(total_amount) as total FROM invoices WHERE shift_id = ? AND status != 'cancelled'",
        (shift_id,),
    ).fetchone()

    expenses = conn.execute(
        "SELECT COUNT(*) as cnt, SUM(amount) as total FROM expenses WHERE shift_id = ?",
        (shift_id,),
    ).fetchone()

    return {
        "shift": dict(shift),
        "invoices_count": invoices["cnt"],
        "invoices_total": invoices["total"] or 0,
        "expenses_count": expenses["cnt"],
        "expenses_total": expenses["total"] or 0,
    }
