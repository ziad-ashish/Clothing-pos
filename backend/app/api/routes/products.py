"""
إدارة المنتجات والـ Variants والأقسام والماركات
"""
import random
import string
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.db.database import get_connection, DB
from app.core.security import get_current_user, require_owner
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/products", tags=["products"])


# ─── Helpers ─────────────────────────────────────────────────

def _generate_barcode(branch_id: int = 1) -> str:
    """توليد باركود فريد SKU"""
    conn = get_connection()
    for _ in range(20):
        chars = string.digits + string.ascii_uppercase
        code = f"BR{branch_id}-{''.join(random.choices(chars, k=8))}"
        exists = conn.execute(
            "SELECT id FROM variants WHERE barcode = ?", (code,)
        ).fetchone()
        if not exists:
            return code
    raise RuntimeError("تعذّر توليد باركود فريد — يُرجى المحاولة مرة أخرى")


def _strip_cost_if_worker(product: dict, role: str) -> dict:
    """يحذف سعر الشراء إذا كان المستخدم عاملاً"""
    if role != "owner":
        product.pop("base_buy_price", None)
        product.pop("buy_price", None)
        product.pop("unit_cost", None)
    return product


# ─── Categories ───────────────────────────────────────────────

class CategoryRequest(BaseModel):
    name: str


@router.get("/categories")
def list_categories(user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, is_active FROM categories WHERE branch_id = 1 ORDER BY name"
    ).fetchall()
    return [dict(r) for r in rows]


@router.post("/categories", status_code=201)
def create_category(req: CategoryRequest, owner: dict = Depends(require_owner)):
    with DB() as conn:
        cur = conn.execute(
            "INSERT INTO categories (name) VALUES (?)", (req.name.strip(),)
        )
    return {"id": cur.lastrowid, "message": "تم إنشاء القسم"}


# ─── Brands ───────────────────────────────────────────────────

@router.get("/brands")
def list_brands(user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, name, is_active FROM brands ORDER BY name"
    ).fetchall()
    return [dict(r) for r in rows]


@router.post("/brands", status_code=201)
def create_brand(req: CategoryRequest, owner: dict = Depends(require_owner)):
    with DB() as conn:
        cur = conn.execute(
            "INSERT OR IGNORE INTO brands (name) VALUES (?)", (req.name.strip(),)
        )
    return {"id": cur.lastrowid, "message": "تم إنشاء الماركة"}


# ─── Products ─────────────────────────────────────────────────

class ProductRequest(BaseModel):
    name: str
    category_id: Optional[int] = None
    brand_id: Optional[int] = None
    base_buy_price: int = 0    # قروش
    base_sell_price: int = 0   # قروش
    description: Optional[str] = None


class VariantInput(BaseModel):
    size: str
    color: str
    barcode: Optional[str] = None
    buy_price: Optional[int] = None
    sell_price: Optional[int] = None
    stock_qty: int = 0
    min_stock_qty: int = 0


class ProductWithVariantsRequest(BaseModel):
    product: ProductRequest
    variants: List[VariantInput] = []


@router.get("/")
def list_products(
    search: Optional[str] = None,
    category_id: Optional[int] = None,
    user: dict = Depends(get_current_user),
):
    conn = get_connection()
    sql = """
        SELECT p.id, p.name, p.base_buy_price, p.base_sell_price,
               p.is_active, p.created_at,
               c.name as category_name, b.name as brand_name,
               COUNT(v.id) as variant_count,
               SUM(v.stock_qty) as total_stock
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN brands b ON p.brand_id = b.id
        LEFT JOIN variants v ON p.id = v.product_id AND v.is_active = 1
        WHERE p.branch_id = 1 AND p.is_active = 1
    """
    params = []
    if search:
        sql += " AND p.name LIKE ?"
        params.append(f"%{search}%")
    if category_id:
        sql += " AND p.category_id = ?"
        params.append(category_id)
    sql += " GROUP BY p.id ORDER BY p.name"

    rows = conn.execute(sql, params).fetchall()
    result = [dict(r) for r in rows]
    if user["role"] != "owner":
        for r in result:
            r.pop("base_buy_price", None)
    return result


@router.get("/{product_id}")
def get_product(product_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    product = conn.execute(
        """
        SELECT p.*, c.name as category_name, b.name as brand_name
        FROM products p
        LEFT JOIN categories c ON p.category_id = c.id
        LEFT JOIN brands b ON p.brand_id = b.id
        WHERE p.id = ? AND p.is_active = 1
        """,
        (product_id,),
    ).fetchone()
    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود")

    variants = conn.execute(
        "SELECT * FROM variants WHERE product_id = ? AND is_active = 1",
        (product_id,),
    ).fetchall()

    result = dict(product)
    result["variants"] = [dict(v) for v in variants]

    if user["role"] != "owner":
        result.pop("base_buy_price", None)
        for v in result["variants"]:
            v.pop("buy_price", None)

    return result


@router.post("/", status_code=201)
def create_product_with_variants(
    req: ProductWithVariantsRequest,
    owner: dict = Depends(require_owner),
):
    if req.product.base_sell_price < 0:
        raise HTTPException(status_code=422, detail="سعر البيع لا يمكن أن يكون سالباً")

    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO products
                (name, category_id, brand_id, base_buy_price, base_sell_price, description, updated_by)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.product.name.strip(),
                req.product.category_id,
                req.product.brand_id,
                req.product.base_buy_price,
                req.product.base_sell_price,
                req.product.description,
                owner["id"],
            ),
        )
        product_id = cur.lastrowid

        for v in req.variants:
            barcode = (v.barcode or "").strip() or _generate_barcode()
            # التحقق من عدم تكرار الباركود
            exists = conn.execute(
                "SELECT id FROM variants WHERE barcode = ?", (barcode,)
            ).fetchone()
            if exists:
                raise HTTPException(
                    status_code=409,
                    detail=f"الباركود {barcode} موجود مسبقاً"
                )
            conn.execute(
                """
                INSERT INTO variants
                    (product_id, size, color, barcode, buy_price, sell_price,
                     stock_qty, min_stock_qty)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    product_id,
                    v.size.strip(),
                    v.color.strip(),
                    barcode,
                    v.buy_price if v.buy_price is not None else req.product.base_buy_price,
                    v.sell_price if v.sell_price is not None else req.product.base_sell_price,
                    v.stock_qty,
                    v.min_stock_qty,
                ),
            )
            # حركة الجرد الافتتاحي
            if v.stock_qty > 0:
                var_id = conn.execute(
                    "SELECT id FROM variants WHERE barcode = ?", (barcode,)
                ).fetchone()["id"]
                conn.execute(
                    """
                    INSERT INTO stock_movements
                        (variant_id, movement_type, qty_change, qty_before, qty_after,
                         cost_per_unit, reference_type, reason, user_id)
                    VALUES (?, 'opening', ?, 0, ?, ?, 'manual', 'جرد افتتاحي', ?)
                    """,
                    (var_id, v.stock_qty, v.stock_qty,
                     v.buy_price if v.buy_price is not None else req.product.base_buy_price,
                     owner["id"]),
                )

        log_activity(
            user_id=owner["id"],
            action="create_product",
            entity_type="product",
            entity_id=product_id,
            details={"name": req.product.name},
        )

    return {"id": product_id, "message": "تم إنشاء المنتج بنجاح"}


@router.put("/{product_id}")
def update_product(
    product_id: int,
    req: ProductRequest,
    owner: dict = Depends(require_owner),
):
    conn = get_connection()
    product = conn.execute(
        "SELECT id FROM products WHERE id = ? AND is_active = 1", (product_id,)
    ).fetchone()
    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود")

    old = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    with DB() as conn:
        conn.execute(
            """
            UPDATE products SET
                name = ?, category_id = ?, brand_id = ?,
                base_buy_price = ?, base_sell_price = ?,
                description = ?, updated_by = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
            WHERE id = ?
            """,
            (
                req.name.strip(),
                req.category_id,
                req.brand_id,
                req.base_buy_price,
                req.base_sell_price,
                req.description,
                owner["id"],
                product_id,
            ),
        )
        log_activity(
            user_id=owner["id"],
            action="price_change",
            entity_type="product",
            entity_id=product_id,
            details={
                "old_sell": dict(old)["base_sell_price"],
                "new_sell": req.base_sell_price,
            },
        )

    return {"message": "تم التعديل بنجاح"}


# ─── Variants ─────────────────────────────────────────────────

@router.get("/{product_id}/variants")
def list_variants(product_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM variants WHERE product_id = ? AND is_active = 1",
        (product_id,),
    ).fetchall()
    result = [dict(r) for r in rows]
    if user["role"] != "owner":
        for v in result:
            v.pop("buy_price", None)
    return result


@router.post("/{product_id}/variants", status_code=201)
def add_variant(product_id: int, v: VariantInput, owner: dict = Depends(require_owner)):
    conn = get_connection()
    product = conn.execute(
        "SELECT * FROM products WHERE id = ? AND is_active = 1", (product_id,)
    ).fetchone()
    if not product:
        raise HTTPException(status_code=404, detail="المنتج غير موجود")

    barcode = (v.barcode or "").strip() or _generate_barcode()
    exists = conn.execute("SELECT id FROM variants WHERE barcode = ?", (barcode,)).fetchone()
    if exists:
        raise HTTPException(status_code=409, detail=f"الباركود {barcode} موجود مسبقاً")

    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO variants
                (product_id, size, color, barcode, buy_price, sell_price,
                 stock_qty, min_stock_qty)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                v.size.strip(),
                v.color.strip(),
                barcode,
                v.buy_price if v.buy_price is not None else product["base_buy_price"],
                v.sell_price if v.sell_price is not None else product["base_sell_price"],
                v.stock_qty,
                v.min_stock_qty,
            ),
        )
        var_id = cur.lastrowid
        if v.stock_qty > 0:
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     cost_per_unit, reference_type, reason, user_id)
                VALUES (?, 'opening', ?, 0, ?, ?, 'manual', 'جرد افتتاحي', ?)
                """,
                (var_id, v.stock_qty, v.stock_qty,
                 v.buy_price if v.buy_price is not None else product["base_buy_price"],
                 owner["id"]),
            )

    return {"id": var_id, "barcode": barcode, "message": "تم إضافة المتغير بنجاح"}


@router.put("/variants/{variant_id}")
def update_variant(variant_id: int, v: VariantInput, owner: dict = Depends(require_owner)):
    conn = get_connection()
    variant = conn.execute("SELECT * FROM variants WHERE id = ?", (variant_id,)).fetchone()
    if not variant:
        raise HTTPException(status_code=404, detail="المتغير غير موجود")

    with DB() as conn:
        conn.execute(
            """
            UPDATE variants SET
                size = ?, color = ?, buy_price = ?, sell_price = ?,
                min_stock_qty = ?,
                updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
            WHERE id = ?
            """,
            (
                v.size.strip(),
                v.color.strip(),
                v.buy_price if v.buy_price is not None else dict(variant)["buy_price"],
                v.sell_price if v.sell_price is not None else dict(variant)["sell_price"],
                v.min_stock_qty,
                variant_id,
            ),
        )
        log_activity(
            user_id=owner["id"],
            action="price_change",
            entity_type="variant",
            entity_id=variant_id,
            details={"old_sell": dict(variant)["sell_price"], "new_sell": v.sell_price},
        )

    return {"message": "تم التعديل بنجاح"}


@router.get("/barcode/{barcode}")
def get_by_barcode(barcode: str, user: dict = Depends(get_current_user)):
    """البحث بالباركود — يُستخدم من شاشة البيع"""
    conn = get_connection()
    row = conn.execute(
        """
        SELECT v.*, p.name as product_name, p.base_sell_price,
               p.base_buy_price, c.name as category_name
        FROM variants v
        JOIN products p ON v.product_id = p.id
        LEFT JOIN categories c ON p.category_id = c.id
        WHERE v.barcode = ? AND v.is_active = 1 AND p.is_active = 1
        """,
        (barcode.strip(),),
    ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="الباركود غير موجود")

    result = dict(row)
    if user["role"] != "owner":
        result.pop("buy_price", None)
        result.pop("base_buy_price", None)

    return result


@router.get("/low-stock/alerts")
def low_stock_alerts(owner: dict = Depends(require_owner)):
    """تنبيهات المخزون المنخفض"""
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT v.id, v.barcode, v.size, v.color, v.stock_qty, v.min_stock_qty,
               p.name as product_name
        FROM variants v
        JOIN products p ON v.product_id = p.id
        WHERE v.is_active = 1 AND p.is_active = 1
          AND v.stock_qty <= v.min_stock_qty AND v.min_stock_qty > 0
        ORDER BY v.stock_qty ASC
        """
    ).fetchall()
    return [dict(r) for r in rows]
