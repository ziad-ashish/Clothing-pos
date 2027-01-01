"""
إدارة المستخدمين — للمالك فقط
"""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from typing import Optional

from app.db.database import get_connection, DB
from app.core.security import hash_password, verify_password, require_owner, get_current_user
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/users", tags=["users"])


class CreateUserRequest(BaseModel):
    username: str
    full_name: str
    role: str
    password: str
    pin: Optional[str] = None

    @field_validator("role")
    @classmethod
    def valid_role(cls, v):
        if v not in ("owner", "worker"):
            raise ValueError("الدور يجب أن يكون owner أو worker")
        return v

    @field_validator("password")
    @classmethod
    def password_min(cls, v):
        if len(v) < 6:
            raise ValueError("كلمة المرور 6 أحرف على الأقل")
        return v


class UpdateUserRequest(BaseModel):
    full_name: Optional[str] = None
    is_active: Optional[bool] = None
    password: Optional[str] = None
    pin: Optional[str] = None


@router.get("/")
def list_users(owner: dict = Depends(require_owner)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, username, full_name, role, is_active, created_at FROM users ORDER BY id"
    ).fetchall()
    return [dict(r) for r in rows]


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_user(req: CreateUserRequest, owner: dict = Depends(require_owner)):
    conn = get_connection()
    existing = conn.execute(
        "SELECT id FROM users WHERE username = ?", (req.username.strip(),)
    ).fetchone()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="اسم المستخدم موجود مسبقاً",
        )

    pin_hash = hash_password(req.pin) if req.pin else None

    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO users (username, full_name, role, password_hash, pin_hash)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                req.username.strip(),
                req.full_name.strip(),
                req.role,
                hash_password(req.password),
                pin_hash,
            ),
        )
        new_id = cur.lastrowid
        log_activity(
            user_id=owner["id"],
            action="create_user",
            entity_type="user",
            entity_id=new_id,
            details={"username": req.username, "role": req.role},
        )

    return {"id": new_id, "message": "تم إنشاء المستخدم بنجاح"}


@router.put("/{user_id}")
def update_user(user_id: int, req: UpdateUserRequest, owner: dict = Depends(require_owner)):
    conn = get_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")

    updates = []
    params = []

    if req.full_name is not None:
        updates.append("full_name = ?")
        params.append(req.full_name.strip())
    if req.is_active is not None:
        updates.append("is_active = ?")
        params.append(1 if req.is_active else 0)
    if req.password:
        if len(req.password) < 6:
            raise HTTPException(status_code=422, detail="كلمة المرور 6 أحرف على الأقل")
        updates.append("password_hash = ?")
        params.append(hash_password(req.password))
    if req.pin:
        if not req.pin.isdigit() or len(req.pin) != 4:
            raise HTTPException(status_code=422, detail="الـ PIN يجب أن يكون 4 أرقام")
        updates.append("pin_hash = ?")
        params.append(hash_password(req.pin))

    if not updates:
        return {"message": "لا يوجد تعديلات"}

    updates.append("updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')")
    params.append(user_id)

    with DB() as conn:
        conn.execute(
            f"UPDATE users SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        log_activity(
            user_id=owner["id"],
            action="update_user",
            entity_type="user",
            entity_id=user_id,
        )

    return {"message": "تم التعديل بنجاح"}


@router.get("/owner-username")
def get_owner_username():
    """يُرجع username المالك للـ PIN dialog — بدون بيانات حساسة"""
    conn = get_connection()
    owner = conn.execute(
        "SELECT username, full_name FROM users WHERE role = 'owner' AND is_active = 1 LIMIT 1"
    ).fetchone()
    if not owner:
        raise HTTPException(status_code=404, detail="لا يوجد مالك")
    return {"username": owner["username"], "full_name": owner["full_name"]}
