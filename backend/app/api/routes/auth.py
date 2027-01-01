"""
مسارات المصادقة: تسجيل الدخول، إنشاء المالك الأول
"""
from fastapi import APIRouter, HTTPException, Request, status
from pydantic import BaseModel, field_validator

from app.db.database import get_connection, DB
from app.core.security import (
    hash_password, verify_password, create_access_token,
    get_current_user, require_owner
)
from app.services.activity_log_service import log_activity
from fastapi import Depends

router = APIRouter(prefix="/auth", tags=["auth"])


# ─── Schemas ──────────────────────────────────────────────────

class SetupOwnerRequest(BaseModel):
    username: str
    full_name: str
    password: str
    pin: str

    @field_validator("password")
    @classmethod
    def password_min_length(cls, v):
        if len(v) < 6:
            raise ValueError("كلمة المرور يجب أن تكون 6 أحرف على الأقل")
        return v

    @field_validator("pin")
    @classmethod
    def pin_4_digits(cls, v):
        if not v.isdigit() or len(v) != 4:
            raise ValueError("الـ PIN يجب أن يكون 4 أرقام")
        return v


class LoginRequest(BaseModel):
    username: str
    password: str


class VerifyPinRequest(BaseModel):
    owner_username: str
    pin: str


# ─── Endpoints ────────────────────────────────────────────────

@router.get("/setup-required")
def check_setup_required():
    """
    هل هذا أول تشغيل؟ (لا يوجد مالك بعد)
    يُستدعى من الـ frontend عند بدء التطبيق
    """
    conn = get_connection()
    owner = conn.execute(
        "SELECT id FROM users WHERE role = 'owner' LIMIT 1"
    ).fetchone()
    return {"setup_required": owner is None}


@router.post("/setup", status_code=status.HTTP_201_CREATED)
def setup_owner(req: SetupOwnerRequest):
    """إنشاء حساب المالك الأول — يُتاح فقط إذا لم يكن هناك مالك"""
    conn = get_connection()
    owner = conn.execute(
        "SELECT id FROM users WHERE role = 'owner' LIMIT 1"
    ).fetchone()
    if owner:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="تم إنشاء حساب المالك مسبقاً",
        )

    with DB() as conn:
        conn.execute(
            """
            INSERT INTO users (username, full_name, role, password_hash, pin_hash)
            VALUES (?, ?, 'owner', ?, ?)
            """,
            (
                req.username.strip(),
                req.full_name.strip(),
                hash_password(req.password),
                hash_password(req.pin),
            ),
        )
    return {"message": "تم إنشاء حساب المالك بنجاح"}


@router.post("/login")
def login(req: LoginRequest, request: Request):
    """تسجيل الدخول — يُرجع JWT token"""
    conn = get_connection()
    user = conn.execute(
        "SELECT * FROM users WHERE username = ? AND is_active = 1",
        (req.username.strip(),),
    ).fetchone()

    if not user or not verify_password(req.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="اسم المستخدم أو كلمة المرور غير صحيحة",
        )

    token = create_access_token(user["id"], user["role"], user["username"])

    # تسجيل عملية الدخول
    log_activity(
        user_id=user["id"],
        action="login",
        ip_address=request.client.host if request.client else None,
    )
    conn.commit()

    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user["id"],
            "username": user["username"],
            "full_name": user["full_name"],
            "role": user["role"],
        },
    }


@router.post("/verify-pin")
def verify_owner_pin(req: VerifyPinRequest):
    """
    التحقق من PIN المالك للموافقة على عمليات حساسة
    — بدون تسجيل خروج العامل الحالي
    """
    conn = get_connection()
    owner = conn.execute(
        "SELECT * FROM users WHERE username = ? AND role = 'owner' AND is_active = 1",
        (req.owner_username.strip(),),
    ).fetchone()

    if not owner or not owner["pin_hash"]:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="حساب المالك غير موجود",
        )

    if not verify_password(req.pin, owner["pin_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="الـ PIN غير صحيح",
        )

    return {"verified": True, "owner_id": owner["id"]}


@router.get("/me")
def get_me(current_user: dict = Depends(get_current_user)):
    """بيانات المستخدم الحالي"""
    conn = get_connection()
    user = conn.execute(
        "SELECT id, username, full_name, role, is_active FROM users WHERE id = ?",
        (current_user["id"],),
    ).fetchone()
    if not user:
        raise HTTPException(status_code=404, detail="المستخدم غير موجود")
    return dict(user)
