"""
نقطة دخول التطبيق — FastAPI
"""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path

from app.core.config import APP_TITLE, APP_VERSION, API_PREFIX, ALLOWED_ORIGINS
from app.db.database import init_db

# ─── تهيئة قاعدة البيانات ────────────────────────────────────
init_db()

app = FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url=None,
)

# ─── CORS ────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── تسجيل الـ Routers ───────────────────────────────────────
from app.api.routes import (
    auth, users, products, stock, sales, returns, shifts,
    reports, settings, printing, backup, customers, dashboard,
    expenses,
)

prefix = API_PREFIX

app.include_router(auth.router, prefix=prefix)
app.include_router(users.router, prefix=prefix)
app.include_router(dashboard.router, prefix=prefix)
app.include_router(products.router, prefix=prefix)
app.include_router(customers.router, prefix=prefix)
app.include_router(expenses.router, prefix=prefix)
app.include_router(stock.router, prefix=prefix)
app.include_router(sales.router, prefix=prefix)
app.include_router(returns.router, prefix=prefix)
app.include_router(shifts.router, prefix=prefix)
app.include_router(reports.router, prefix=prefix)
app.include_router(settings.router, prefix=prefix)
app.include_router(printing.router, prefix=prefix)
app.include_router(backup.router, prefix=prefix)

# ─── Static Files (Frontend) ─────────────────────────────────
FRONTEND_DIR = Path(__file__).parent.parent.parent / "frontend"

if FRONTEND_DIR.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND_DIR)), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        return FileResponse(str(FRONTEND_DIR / "index.html"))

    @app.get("/{path:path}", include_in_schema=False)
    async def serve_spa(path: str):
        """
        Single Page Application — يُرجع index.html لكل مسار غير API
        """
        file_path = FRONTEND_DIR / path
        if file_path.exists() and file_path.is_file():
            return FileResponse(str(file_path))
        return FileResponse(str(FRONTEND_DIR / "index.html"))


# ─── Error Handlers ──────────────────────────────────────────

@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": "حدث خطأ غير متوقع — يُرجى المحاولة مرة أخرى أو الاتصال بالدعم"},
    )


@app.get(f"{API_PREFIX}/health")
def health():
    return {"status": "ok", "version": APP_VERSION}
