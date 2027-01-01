@echo off
"g:\projects\Clothing pos\venv\Scripts\python.exe" -c "import sys; sys.path.insert(0,'g:/projects/Clothing pos/backend'); from app.main import app; print('OK: app loaded')" 2>&1
echo Exit: %errorlevel%
