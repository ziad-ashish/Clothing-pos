import os
import sys
import webbrowser
import time
import threading
import uvicorn

# إضافة مجلد backend للمسارات للعثور على تطبيق FastAPI
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(BASE_DIR, "backend")
sys.path.insert(0, backend_dir)

def open_browser():
    """فتح المتصفح بعد تأخير بسيط للتأكد من عمل الخادم"""
    time.sleep(3)
    print("جاري فتح التطبيق في المتصفح...")
    webbrowser.open("http://127.0.0.1:8000")

if __name__ == "__main__":
    print("--- نظام إدارة محل الملابس (Clothing POS) ---")
    print("جاري تشغيل الخادم...")
    
    # تشغيل فتح المتصفح في خيط منفصل
    browser_thread = threading.Thread(target=open_browser)
    browser_thread.daemon = True
    browser_thread.start()
    
    # تشغيل خادم uvicorn
    try:
        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            reload=False,
            log_level="info"
        )
    except KeyboardInterrupt:
        print("\nتم إيقاف التطبيق.")
    except Exception as e:
        print(f"\nحدث خطأ أثناء التشغيل: {e}")
