"""
مسارات الـ Backup والاستعادة
"""
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.db.database import DB_PATH
from app.core.security import require_owner
from app.services.settings_service import get_setting, get_setting_int

router = APIRouter(prefix="/backup", tags=["backup"])

BACKUP_DIR = Path(__file__).parent.parent.parent.parent / "backups"
BACKUP_DIR.mkdir(parents=True, exist_ok=True)


def _make_backup_filename() -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"pos_backup_{ts}.db"


@router.post("/create")
def create_backup(owner: dict = Depends(require_owner)):
    """
    يُنشئ نسخة احتياطية باستخدام SQLite Backup API.
    يُرسَل للمسار المحدد في الإعدادات أيضًا إذا كان محدداً.
    """
    import sqlite3

    filename = _make_backup_filename()
    local_path = BACKUP_DIR / filename

    # SQLite Backup API — الطريقة الصحيحة (ليست نسخ ملف)
    src = sqlite3.connect(str(DB_PATH))
    dst = sqlite3.connect(str(local_path))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    # نسخ لمسار خارجي إذا كان محدداً
    external_path = get_setting("backup_path", "")
    external_copied = False
    if external_path:
        ext_dir = Path(external_path)
        if ext_dir.exists() and ext_dir.is_dir():
            shutil.copy2(str(local_path), str(ext_dir / filename))
            external_copied = True

    # حذف النسخ القديمة
    keep_days = get_setting_int("backup_keep_days", 30)
    _cleanup_old_backups(keep_days)

    return {
        "filename": filename,
        "path": str(local_path),
        "size_bytes": local_path.stat().st_size,
        "external_copied": external_copied,
        "message": "تم إنشاء النسخة الاحتياطية بنجاح",
    }


def _cleanup_old_backups(keep_days: int):
    """حذف النسخ الأقدم من X يوم"""
    cutoff = datetime.now().timestamp() - (keep_days * 86400)
    for f in BACKUP_DIR.glob("pos_backup_*.db"):
        if f.stat().st_mtime < cutoff:
            f.unlink()


@router.get("/list")
def list_backups(owner: dict = Depends(require_owner)):
    files = sorted(BACKUP_DIR.glob("pos_backup_*.db"), reverse=True)
    return [
        {
            "filename": f.name,
            "size_bytes": f.stat().st_size,
            "created_at": datetime.fromtimestamp(f.stat().st_mtime).isoformat(),
        }
        for f in files
    ]


@router.get("/download/{filename}")
def download_backup(filename: str, owner: dict = Depends(require_owner)):
    # منع path traversal
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="اسم الملف غير صالح")

    path = BACKUP_DIR / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="الملف غير موجود")

    return FileResponse(
        str(path),
        media_type="application/octet-stream",
        filename=filename,
    )


class RestoreRequest(BaseModel):
    filename: str
    confirm: bool = False


@router.post("/restore")
def restore_backup(req: RestoreRequest, owner: dict = Depends(require_owner)):
    """
    استعادة قاعدة البيانات من نسخة احتياطية.
    يُنشئ نسخة من الحالية أولاً ثم يُحل محلها.
    """
    if not req.confirm:
        return {
            "message": "يرجى إرسال confirm=true لتأكيد الاستعادة",
            "warning": "سيتم استبدال قاعدة البيانات الحالية! تأكد من إغلاق جميع الاتصالات.",
        }

    if "/" in req.filename or "\\" in req.filename or ".." in req.filename:
        raise HTTPException(status_code=400, detail="اسم الملف غير صالح")

    backup_file = BACKUP_DIR / req.filename
    if not backup_file.exists():
        raise HTTPException(status_code=404, detail="ملف النسخة الاحتياطية غير موجود")

    # نسخ احتياطي للحالة الراهنة أولاً
    import sqlite3
    pre_restore = BACKUP_DIR / f"pre_restore_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
    src = sqlite3.connect(str(DB_PATH))
    dst = sqlite3.connect(str(pre_restore))
    try:
        src.backup(dst)
    finally:
        dst.close()
        src.close()

    # استعادة
    import shutil
    shutil.copy2(str(backup_file), str(DB_PATH))

    return {
        "message": "تمت الاستعادة بنجاح",
        "pre_restore_backup": pre_restore.name,
        "warning": "يُنصَح بإعادة تشغيل التطبيق بعد الاستعادة",
    }
