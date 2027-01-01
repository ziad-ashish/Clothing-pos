@echo off
chcp 65001 >nul
title Smart System — التثبيت

echo.
echo  ╔══════════════════════════════════════╗
echo  ║     Smart System - التثبيت          ║
echo  ╚══════════════════════════════════════╝
echo.

:: Check Python 3.11+
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo  [ERROR] Python غير مثبت!
    echo  يرجى تثبيت Python 3.11 من: https://python.org/downloads
    pause
    exit /b 1
)

echo  [1/3] إنشاء البيئة الافتراضية...
python -m venv "%~dp0..\venv"
if %errorlevel% neq 0 (
    echo  [ERROR] فشل إنشاء البيئة الافتراضية
    pause
    exit /b 1
)

echo  [2/3] تثبيت المتطلبات...
"%~dp0..\venv\Scripts\pip" install --upgrade pip
"%~dp0..\venv\Scripts\pip" install -r "%~dp0..\backend\requirements.txt"
if %errorlevel% neq 0 (
    echo  [ERROR] فشل تثبيت المتطلبات
    pause
    exit /b 1
)

echo  [3/3] إنشاء مجلدات البيانات...
if not exist "%~dp0..\data" mkdir "%~dp0..\data"
if not exist "%~dp0..\backend\backups" mkdir "%~dp0..\backend\backups"
if not exist "%~dp0..\backend\simulator_output" mkdir "%~dp0..\backend\simulator_output"

echo.
echo  ╔══════════════════════════════════════╗
echo  ║  تم التثبيت بنجاح!                  ║
echo  ║  شغّل start.bat لبدء النظام          ║
echo  ╚══════════════════════════════════════╝
echo.
echo  ملاحظة: ضع ملف الخط العربي في مجلد backend/fonts/
echo  (مثال: NotoNaskhArabic-Regular.ttf)
echo  يمكن تحميله من: https://fonts.google.com/noto/specimen/Noto+Naskh+Arabic
echo.
pause
