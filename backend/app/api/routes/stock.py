"""
مسارات المخزون: استلام بضاعة، تعديل يدوي، حركات، استيراد Excel
"""
import io
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, status
from pydantic import BaseModel

from app.db.database import get_connection, DB
from app.core.security import require_owner, get_current_user
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/stock", tags=["stock"])


# ─── Schemas ─────────────────────────────────────────────────

class PurchaseOrderItemInput(BaseModel):
    variant_id: int
    qty: int
    cost_per_unit: int  # قروش


class PurchaseOrderRequest(BaseModel):
    supplier_name: Optional[str] = None
    notes: Optional[str] = None
    items: List[PurchaseOrderItemInput]


class StockAdjustmentRequest(BaseModel):
    variant_id: int
    new_qty: int
    reason: str


# ─── استلام بضاعة جديدة ───────────────────────────────────────

@router.post("/purchase-orders", status_code=201)
def receive_purchase_order(req: PurchaseOrderRequest, owner: dict = Depends(require_owner)):
    if not req.items:
        raise HTTPException(status_code=422, detail="لا توجد أصناف في الطلب")

    conn = get_connection()
    # التحقق من وجود الـ variants
    for item in req.items:
        v = conn.execute("SELECT id FROM variants WHERE id = ?", (item.variant_id,)).fetchone()
        if not v:
            raise HTTPException(status_code=404, detail=f"المتغير {item.variant_id} غير موجود")
        if item.qty <= 0:
            raise HTTPException(status_code=422, detail="الكمية يجب أن تكون أكبر من صفر")
        if item.cost_per_unit < 0:
            raise HTTPException(status_code=422, detail="سعر الشراء لا يمكن أن يكون سالباً")

    total_cost = sum(i.qty * i.cost_per_unit for i in req.items)

    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO purchase_orders
                (supplier_name, notes, total_cost, status, user_id, received_at)
            VALUES (?, ?, ?, 'received', ?, strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            """,
            (req.supplier_name, req.notes, total_cost, owner["id"]),
        )
        po_id = cur.lastrowid

        for item in req.items:
            conn.execute(
                """
                INSERT INTO purchase_order_items
                    (purchase_order_id, variant_id, qty, cost_per_unit)
                VALUES (?, ?, ?, ?)
                """,
                (po_id, item.variant_id, item.qty, item.cost_per_unit),
            )
            # تحديث الرصيد
            current = conn.execute(
                "SELECT stock_qty FROM variants WHERE id = ?", (item.variant_id,)
            ).fetchone()["stock_qty"]

            new_qty = current + item.qty
            conn.execute(
                "UPDATE variants SET stock_qty = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (new_qty, item.variant_id),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     cost_per_unit, reference_id, reference_type, reason, user_id)
                VALUES (?, 'purchase', ?, ?, ?, ?, ?, 'purchase_order', 'استلام بضاعة', ?)
                """,
                (item.variant_id, item.qty, current, new_qty,
                 item.cost_per_unit, po_id, owner["id"]),
            )

        log_activity(
            user_id=owner["id"],
            action="purchase_order",
            entity_type="purchase_order",
            entity_id=po_id,
            details={"total_cost": total_cost, "items": len(req.items)},
        )

    return {"id": po_id, "message": "تم استلام البضاعة وتحديث المخزون"}


@router.get("/purchase-orders")
def list_purchase_orders(owner: dict = Depends(require_owner)):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT po.*, u.full_name as user_name
        FROM purchase_orders po
        JOIN users u ON po.user_id = u.id
        ORDER BY po.created_at DESC LIMIT 100
        """
    ).fetchall()
    return [dict(r) for r in rows]


# ─── تعديل يدوي ───────────────────────────────────────────────

@router.post("/adjust")
def adjust_stock(req: StockAdjustmentRequest, owner: dict = Depends(require_owner)):
    if not req.reason.strip():
        raise HTTPException(status_code=422, detail="السبب مطلوب للتعديل اليدوي")

    conn = get_connection()
    variant = conn.execute("SELECT * FROM variants WHERE id = ?", (req.variant_id,)).fetchone()
    if not variant:
        raise HTTPException(status_code=404, detail="المتغير غير موجود")

    old_qty = variant["stock_qty"]
    diff = req.new_qty - old_qty

    with DB() as conn:
        conn.execute(
            "UPDATE variants SET stock_qty = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
            (req.new_qty, req.variant_id),
        )
        conn.execute(
            """
            INSERT INTO stock_movements
                (variant_id, movement_type, qty_change, qty_before, qty_after,
                 reference_type, reason, user_id)
            VALUES (?, 'adjustment', ?, ?, ?, 'manual', ?, ?)
            """,
            (req.variant_id, diff, old_qty, req.new_qty, req.reason, owner["id"]),
        )
        log_activity(
            user_id=owner["id"],
            action="stock_adjustment",
            entity_type="variant",
            entity_id=req.variant_id,
            details={"old": old_qty, "new": req.new_qty, "reason": req.reason},
        )

    return {"message": "تم تعديل المخزون بنجاح"}


# ─── حركات المخزون ────────────────────────────────────────────

@router.get("/movements")
def get_movements(
    variant_id: Optional[int] = None,
    limit: int = 100,
    owner: dict = Depends(require_owner),
):
    conn = get_connection()
    sql = """
        SELECT sm.*, v.barcode, p.name as product_name, v.size, v.color,
               u.full_name as user_name
        FROM stock_movements sm
        JOIN variants v ON sm.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        JOIN users u ON sm.user_id = u.id
        WHERE 1=1
    """
    params = []
    if variant_id:
        sql += " AND sm.variant_id = ?"
        params.append(variant_id)
    sql += " ORDER BY sm.created_at DESC LIMIT ?"
    params.append(limit)

    rows = conn.execute(sql, params).fetchall()
    return [dict(r) for r in rows]


# ─── استيراد Excel ────────────────────────────────────────────

@router.get("/import-template")
def get_import_template():
    """
    يُرجع تعليمات الـ template — الملف الفعلي في المجلد /docs
    """
    return {
        "message": "قالب الاستيراد موجود في مجلد docs/import_template.xlsx",
        "columns": [
            "product_name", "category", "brand",
            "size", "color", "barcode",
            "buy_price", "sell_price", "stock_qty", "min_stock_qty"
        ],
        "notes": [
            "الأسعار بالجنيه (أو القرش — حدد في خانة العملة)",
            "الباركود اختياري — يُولَّد تلقائياً إذا تُرك فارغاً",
            "القسم والماركة يُنشآن تلقائياً إذا لم يكونا موجودَين"
        ]
    }


@router.post("/import-excel", status_code=202)
async def import_excel(
    file: UploadFile = File(...),
    price_unit: str = "piaster",   # piaster أو pound
    owner: dict = Depends(require_owner),
):
    """
    استيراد منتجات من Excel.
    price_unit: 'piaster' الأسعار بالقروش، 'pound' الأسعار بالجنيه
    """
    try:
        import openpyxl  # type: ignore
    except ImportError:
        raise HTTPException(
            status_code=500,
            detail="مكتبة openpyxl غير مثبتة — شغّل: pip install openpyxl"
        )

    import random
    import string

    content = await file.read()
    wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
    ws = wb.active

    multiplier = 1 if price_unit == "piaster" else 100

    headers = [str(ws.cell(1, c).value or "").strip().lower() for c in range(1, ws.max_column + 1)]
    required = {"product_name", "size", "color", "sell_price"}
    missing = required - set(headers)
    if missing:
        raise HTTPException(status_code=422, detail=f"الأعمدة المفقودة: {missing}")

    def col(row, name):
        idx = headers.index(name) + 1
        return ws.cell(row, idx).value

    errors = []
    success = 0

    with DB() as conn:
        for row_num in range(2, ws.max_row + 1):
            try:
                product_name = str(col(row_num, "product_name") or "").strip()
                if not product_name:
                    continue

                size = str(col(row_num, "size") or "").strip()
                color = str(col(row_num, "color") or "").strip()
                sell_price = int(float(col(row_num, "sell_price") or 0) * multiplier)
                buy_price = int(float(col(row_num, "buy_price") or 0) * multiplier) if "buy_price" in headers else 0
                stock_qty = int(col(row_num, "stock_qty") or 0) if "stock_qty" in headers else 0
                min_stock = int(col(row_num, "min_stock_qty") or 0) if "min_stock_qty" in headers else 0
                category_name = str(col(row_num, "category") or "").strip() if "category" in headers else ""
                brand_name = str(col(row_num, "brand") or "").strip() if "brand" in headers else ""
                barcode = str(col(row_num, "barcode") or "").strip() if "barcode" in headers else ""

                # قسم
                cat_id = None
                if category_name:
                    cat = conn.execute("SELECT id FROM categories WHERE name = ?", (category_name,)).fetchone()
                    if cat:
                        cat_id = cat["id"]
                    else:
                        cur2 = conn.execute("INSERT INTO categories (name) VALUES (?)", (category_name,))
                        cat_id = cur2.lastrowid

                # ماركة
                brand_id = None
                if brand_name:
                    br = conn.execute("SELECT id FROM brands WHERE name = ?", (brand_name,)).fetchone()
                    if br:
                        brand_id = br["id"]
                    else:
                        cur2 = conn.execute("INSERT OR IGNORE INTO brands (name) VALUES (?)", (brand_name,))
                        brand_id = cur2.lastrowid

                # منتج
                product = conn.execute(
                    "SELECT id FROM products WHERE name = ? AND branch_id = 1", (product_name,)
                ).fetchone()
                if product:
                    product_id = product["id"]
                else:
                    cur2 = conn.execute(
                        """
                        INSERT INTO products
                            (name, category_id, brand_id, base_buy_price, base_sell_price, updated_by)
                        VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        (product_name, cat_id, brand_id, buy_price, sell_price, owner["id"]),
                    )
                    product_id = cur2.lastrowid

                # باركود
                if not barcode:
                    chars = string.digits + string.ascii_uppercase
                    barcode = f"BR1-{''.join(random.choices(chars, k=8))}"

                # variant
                exists_var = conn.execute(
                    "SELECT id FROM variants WHERE barcode = ?", (barcode,)
                ).fetchone()
                if exists_var:
                    errors.append(f"سطر {row_num}: الباركود {barcode} موجود مسبقاً")
                    continue

                cur2 = conn.execute(
                    """
                    INSERT INTO variants
                        (product_id, size, color, barcode, buy_price, sell_price,
                         stock_qty, min_stock_qty)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (product_id, size, color, barcode, buy_price, sell_price, stock_qty, min_stock),
                )
                var_id = cur2.lastrowid

                if stock_qty > 0:
                    conn.execute(
                        """
                        INSERT INTO stock_movements
                            (variant_id, movement_type, qty_change, qty_before, qty_after,
                             cost_per_unit, reference_type, reason, user_id)
                        VALUES (?, 'opening', ?, 0, ?, ?, 'manual', 'استيراد Excel', ?)
                        """,
                        (var_id, stock_qty, stock_qty, buy_price, owner["id"]),
                    )

                success += 1

            except Exception as e:
                errors.append(f"سطر {row_num}: {str(e)}")

    return {
        "message": f"تم الاستيراد: {success} صنف بنجاح، {len(errors)} خطأ",
        "success": success,
        "errors": errors[:50],  # أول 50 خطأ
    }
