import os
import sys
import threading
import time
import socket
import uvicorn
import webview
import logging
from pathlib import Path
from datetime import datetime

# إعداد الـ Logging الاحترافي
LOGS_DIR = Path(__file__).parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)
LOG_FILE = LOGS_DIR / f"app_{datetime.now().strftime('%Y%m%d')}.log"

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE, encoding='utf-8'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("SmartPOS")

# تحديد المسار الرئيسي للمشروع
BASE_DIR = Path(__file__).parent.resolve()
BACKEND_DIR = BASE_DIR / "backend"

# إضافة مسار backend للبحث عن التطبيق
sys.path.insert(0, str(BACKEND_DIR))

def is_port_in_use(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        return s.connect_ex(('127.0.0.1', port)) == 0

def run_server(port):
    """تشغيل الخادم في الخلفية مع معالجة استباقية للأخطاء"""
    try:
        logger.info(f"جاري محاولة بدء الخادم على المنفذ {port}...")
        from app.main import app
        
        # إعدادات uvicorn احترافية
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            access_log=False,
            timeout_keep_alive=65,
            limit_concurrency=100
        )
        server = uvicorn.Server(config)
        server.run()
    except Exception as e:
        logger.error(f"خطأ حرج في الخادم: {e}", exc_info=True)

class POSApp:
    def __init__(self):
        self.port = 8000
        self.window = None

    def find_free_port(self):
        if is_port_in_use(self.port):
            logger.warning(f"المنفذ {self.port} مشغول، جاري البحث عن منفذ بديل...")
            self.port = 8001
            while is_port_in_use(self.port):
                self.port += 1
        logger.info(f"تم حجز المنفذ {self.port} للتطبيق.")

    def on_closed(self):
        logger.info("تم إغلاق نافذة التطبيق. جاري إنهاء العمليات...")
        os._exit(0)

    def run(self):
        self.find_free_port()

        # بدء تشغيل الخادم في خيط منفصل
        server_thread = threading.Thread(target=run_server, args=(self.port,), daemon=True)
        server_thread.start()

        # انتظار ذكي: التحقق من جاهزية المنفذ بدلاً من مجرد sleep
        max_retries = 10
        ready = False
        for i in range(max_retries):
            if is_port_in_use(self.port):
                ready = True
                break
            time.sleep(0.5)
        
        if not ready:
            logger.error("فشل الخادم في العمل خلال الوقت المحدد.")
            return

        url = f"http://127.0.0.1:{self.port}"
        logger.info(f"التطبيق جاهز على {url}")

        # إنشاء النافذة بإعدادات احترافية
        self.window = webview.create_window(
            title='Smart System - Clothing POS | نظام إدارة محل الملابس',
            url=url,
            width=1280,
            height=800,
            min_size=(1024, 768),
            confirm_close=True, # سؤال المستخدم قبل الإغلاق
            background_color='#121212'
        )
        
        self.window.events.closed += self.on_closed
        
        # بدء محرك العرض
        # gui='edgehtml' أو 'cef' يضمن أداء أفضل على ويندوز
        webview.start(debug=False)

if __name__ == "__main__":
    print("\n" + "═"*45)
    print("   Smart System - Clothing POS v1.0.0")
    print("   نظام إدارة محل الملابس - النسخة الاحترافية")
    print("═"*45 + "\n")
    
    app_instance = POSApp()
    try:
        app_instance.run()
    except Exception as e:
        logger.critical(f"فشل تشغيل التطبيق بالكامل: {e}")
        input("\nاضغط Enter للخروج...")
