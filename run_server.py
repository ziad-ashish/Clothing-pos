"""
نقطة تشغيل بسيطة — يُشغَّل من جذر المشروع
"""
import sys
import os

# أضف مجلد backend للـ path حتى يُعثَر على app.main
backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
sys.path.insert(0, backend_dir)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=9090,
        reload=False,
    )
