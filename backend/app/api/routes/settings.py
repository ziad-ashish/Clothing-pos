"""
مسارات الإعدادات
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from typing import Optional

from app.db.database import get_connection
from app.core.security import require_owner, get_current_user
from app.services.settings_service import get_all_settings, set_setting
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingUpdate(BaseModel):
    value: str


class BulkSettingsUpdate(BaseModel):
    settings: dict  # {key: value}


@router.get("/")
def get_settings(owner: dict = Depends(require_owner)):
    return get_all_settings()


@router.get("/public")
def get_public_settings(user: dict = Depends(get_current_user)):
    """
    إعدادات عامة يحتاجها العامل (اسم المحل، العملة)
    بدون أسعار الشراء أو قواعد الأعمال الحساسة
    """
    conn = get_connection()
    public_keys = ["shop_name", "shop_address", "shop_phone",
                   "currency_name", "currency_subunit", "printer_simulator"]
    rows = conn.execute(
        f"SELECT key, value FROM settings WHERE key IN ({','.join('?' * len(public_keys))})",
        public_keys,
    ).fetchall()
    return {r["key"]: r["value"] for r in rows}


@router.put("/{key}")
def update_setting(key: str, req: SettingUpdate, owner: dict = Depends(require_owner)):
    set_setting(key, req.value, owner["id"])

    log_activity(
        user_id=owner["id"],
        action="settings_change",
        details={"key": key, "value": req.value},
    )

    get_connection().commit()
    return {"message": f"تم تحديث الإعداد: {key}"}


@router.put("/")
def bulk_update_settings(req: BulkSettingsUpdate, owner: dict = Depends(require_owner)):
    for key, value in req.settings.items():
        set_setting(key, str(value), owner["id"])

    log_activity(
        user_id=owner["id"],
        action="settings_change",
        details={"keys": list(req.settings.keys())},
    )

    get_connection().commit()
    return {"message": f"تم تحديث {len(req.settings)} إعداد"}
