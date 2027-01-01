@echo off
chcp 65001 >nul
"g:\projects\Clothing pos\venv\Scripts\python.exe" "g:\projects\Clothing pos\test_basic.py"
echo Exit code: %errorlevel%
