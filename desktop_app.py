import os
import sys
import threading
import time
import uvicorn
import webview

# إضافة مجلد backend للمسارات للعثور على تطبيق FastAPI
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
backend_dir = os.path.join(BASE_DIR, "backend")
sys.path.insert(0, backend_dir)

def run_server():
    """تشغيل خادم uvicorn في خيط منفصل"""
    try:
        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            reload=False,
            log_level="error" # تقليل السجلات لتجنب ازدحام الكونسول
        )
    except Exception as e:
        print(f"خطأ في الخادم: {e}")

if __name__ == "__main__":
    # تشغيل الخادم في خيط منفصل
    server_thread = threading.Thread(target=run_server)
    server_thread.daemon = True
    server_thread.start()

    # انتظر قليلاً حتى يبدأ الخادم
    time.sleep(2)

    # إنشاء وفتح نافذة التطبيق
    print("جاري تشغيل التطبيق...")
    window = webview.create_window(
        'نظام إدارة محل الملابس - Clothing POS', 
        'http://127.0.0.1:8000',
        width=1200,
        height=800,
        min_size=(1000, 700)
    )
    
    webview.start()
