"""
إدارة العملاء ونقاط الولاء
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional, List

from app.db.database import get_connection, DB
from app.core.security import get_current_user
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/customers", tags=["customers"])

class CustomerCreate(BaseModel):
    name: str
    phone: Optional[str] = None
    notes: Optional[str] = None

class CustomerUpdate(BaseModel):
    name: Optional[str] = None
    phone: Optional[str] = None
    notes: Optional[str] = None
    is_active: Optional[bool] = None

@router.get("/")
def list_customers(current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, phone, notes, points, is_active, created_at FROM customers WHERE is_active = 1 ORDER BY name"
    ).fetchall()
    return [dict(r) for r in rows]

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_customer(req: CustomerCreate, current_user: dict = Depends(get_current_user)):
    with DB() as conn:
        cur = conn.execute(
            "INSERT INTO customers (name, phone, notes) VALUES (?, ?, ?)",
            (req.name.strip(), req.phone.strip() if req.phone else None, req.notes)
        )
        new_id = cur.lastrowid
        log_activity(
            user_id=current_user["id"],
            action="create_customer",
            entity_type="customer",
            entity_id=new_id,
            details={"name": req.name}
        )
    return {"id": new_id, "message": "تم إضافة العميل بنجاح"}

@router.get("/{customer_id}")
def get_customer(customer_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    row = conn.execute("SELECT * FROM customers WHERE id = ?", (customer_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="العميل غير موجود")
    return dict(row)

@router.put("/{customer_id}")
def update_customer(customer_id: int, req: CustomerUpdate, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    row = conn.execute("SELECT id FROM customers WHERE id = ?", (customer_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="العميل غير موجود")

    updates = []
    params = []
    if req.name is not None:
        updates.append("name = ?")
        params.append(req.name.strip())
    if req.phone is not None:
        updates.append("phone = ?")
        params.append(req.phone.strip())
    if req.notes is not None:
        updates.append("notes = ?")
        params.append(req.notes)
    if req.is_active is not None:
        updates.append("is_active = ?")
        params.append(1 if req.is_active else 0)

    if not updates:
        return {"message": "لا توجد تعديلات"}

    params.append(customer_id)
    with DB() as conn:
        conn.execute(f"UPDATE customers SET {', '.join(updates)} WHERE id = ?", params)
        log_activity(
            user_id=current_user["id"],
            action="update_customer",
            entity_type="customer",
            entity_id=customer_id
        )
    return {"message": "تم تحديث بيانات العميل"}

@router.get("/{customer_id}/history")
def get_customer_history(customer_id: int, current_user: dict = Depends(get_current_user)):
    conn = get_connection()
    # جلب آخر 10 فواتير للعميل
    rows = conn.execute(
        """
        SELECT id, invoice_number, total_amount, status, created_at
        FROM invoices
        WHERE customer_id = ?
        ORDER BY created_at DESC
        LIMIT 10
        """,
        (customer_id,)
    ).fetchall()
    return [dict(r) for r in rows]
