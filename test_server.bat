@echo off
chcp 65001 >nul
echo Starting server test...
"g:\projects\Clothing pos\venv\Scripts\python.exe" -c "
import sys, time, threading, urllib.request
sys.path.insert(0, 'g:/projects/Clothing pos/backend')

import uvicorn
from app.main import app

def run():
    uvicorn.run(app, host='127.0.0.1', port=8765, log_level='error')

t = threading.Thread(target=run, daemon=True)
t.start()
time.sleep(3)

try:
    # اختبار health endpoint
    r = urllib.request.urlopen('http://127.0.0.1:8765/api/v1/health', timeout=5)
    data = r.read().decode()
    print('HEALTH:', data)

    # اختبار setup-required
    r2 = urllib.request.urlopen('http://127.0.0.1:8765/api/v1/auth/setup-required', timeout=5)
    data2 = r2.read().decode()
    print('SETUP:', data2)

    print('=== Server tests PASSED ===')
except Exception as e:
    print('ERROR:', e)
    import traceback; traceback.print_exc()
"
echo Exit: %errorlevel%
