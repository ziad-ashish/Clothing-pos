@echo off
chcp 65001 >nul
title Smart System — Clothing POS

echo.
echo  ╔══════════════════════════════════════╗
echo  ║      Smart System - Clothing POS     ║
echo  ║      نظام إدارة محل الملابس           ║
echo  ╚══════════════════════════════════════╝
echo.

:: Check Python
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Python غير مثبت!
    echo  يرجى تثبيت Python 3.11 أو أحدث من: https://python.org
    pause
    exit /b 1
)

:: Check if venv exists
if not exist "%~dp0..\venv\Scripts\activate.bat" (
    echo  [INFO] إنشاء البيئة الافتراضية...
    python -m venv "%~dp0..\venv"
    echo  [INFO] تثبيت المتطلبات...
    "%~dp0..\venv\Scripts\pip" install -r "%~dp0..\backend\requirements.txt"
)

echo  [INFO] تشغيل الخادم...
echo  [INFO] افتح المتصفح على: http://localhost:8000
echo  [INFO] اضغط Ctrl+C لإيقاف التشغيل
echo.

:: Open browser after 3 seconds
start "" /b timeout /t 3 /nobreak >nul
start "" "http://localhost:8000"

:: Start server from project root
"%~dp0..\venv\Scripts\python.exe" "%~dp0..\run_server.py"

pause
