"""
إدارة المصروفات
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional
from app.db.database import get_connection, DB
from app.core.security import get_current_user, require_owner
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/expenses", tags=["expenses"])

class ExpenseCreate(BaseModel):
    category: str
    amount: int  # بالقروش
    notes: Optional[str] = None

@router.get("/")
def list_expenses(current_user: dict = Depends(require_owner)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT e.*, u.full_name as user_name FROM expenses e JOIN users u ON e.user_id = u.id ORDER BY e.created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_expense(req: ExpenseCreate, current_user: dict = Depends(get_current_user)):
    with DB() as conn:
        cur = conn.execute(
            "INSERT INTO expenses (user_id, category, amount, notes) VALUES (?, ?, ?, ?)",
            (current_user["id"], req.category, req.amount, req.notes)
        )
        new_id = cur.lastrowid
        log_activity(
            user_id=current_user["id"],
            action="create_expense",
            entity_type="expense",
            entity_id=new_id,
            details={"category": req.category, "amount": req.amount}
        )
    return {"id": new_id, "message": "تم تسجيل المصروف بنجاح"}

@router.delete("/{expense_id}")
def delete_expense(expense_id: int, current_user: dict = Depends(require_owner)):
    with DB() as conn:
        conn.execute("DELETE FROM expenses WHERE id = ?", (expense_id,))
        log_activity(
            user_id=current_user["id"],
            action="delete_expense",
            entity_type="expense",
            entity_id=expense_id
        )
    return {"message": "تم حذف المصروف"}
