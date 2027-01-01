@echo off
chcp 65001 >nul
title Smart System — نسخة احتياطية

echo إنشاء نسخة احتياطية...
"%~dp0..\venv\Scripts\python" -c "
import sys
sys.path.insert(0, r'%~dp0..\backend')
from app.db.database import init_db, DB_PATH
import sqlite3
from datetime import datetime
from pathlib import Path

init_db()
backup_dir = Path(r'%~dp0..\backend\backups')
backup_dir.mkdir(exist_ok=True)
filename = backup_dir / f'pos_backup_{datetime.now().strftime(\"%Y%m%d_%H%M%S\")}.db'
src = sqlite3.connect(str(DB_PATH))
dst = sqlite3.connect(str(filename))
src.backup(dst)
dst.close()
src.close()
print(f'تم: {filename}')
print(f'الحجم: {filename.stat().st_size / 1024:.1f} KB')
"

pause
