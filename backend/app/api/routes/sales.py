"""
مسارات البيع — POS
"""
from datetime import date
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator

from app.db.database import get_connection, DB
from app.core.security import get_current_user, require_owner, verify_password
from app.core.exceptions import BusinessRuleError, InsufficientStockError
from app.services.settings_service import get_setting_int, get_setting_bool
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/sales", tags=["sales"])


# ─── Schemas ─────────────────────────────────────────────────

class SaleItem(BaseModel):
    variant_id: int
    qty: int
    unit_price: int       # قروش — يُرسَل من الـ frontend ويُتحقق منه
    line_discount: int = 0

    @field_validator("qty")
    @classmethod
    def qty_positive(cls, v):
        if v <= 0:
            raise ValueError("الكمية يجب أن تكون أكبر من صفر")
        return v


class PaymentInput(BaseModel):
    payment_type: str   # cash / card / wallet
    amount: int
    reference_no: Optional[str] = None

    @field_validator("payment_type")
    @classmethod
    def valid_type(cls, v):
        if v not in ("cash", "card", "wallet"):
            raise ValueError("طريقة الدفع غير صحيحة")
        return v


class CreateInvoiceRequest(BaseModel):
    items: List[SaleItem]
    payments: List[PaymentInput]
    customer_id: Optional[int] = None
    invoice_discount: int = 0    # خصم على الفاتورة كلها بالقروش
    notes: Optional[str] = None
    owner_approved: bool = False  # هل وافق المالك على تجاوز الحدود؟


class HoldInvoiceRequest(BaseModel):
    items: List[SaleItem]
    label: Optional[str] = None


# ─── Helpers ─────────────────────────────────────────────────

def _next_invoice_number(conn) -> str:
    today = date.today().strftime("%Y%m%d")
    row = conn.execute(
        "SELECT COUNT(*) as cnt FROM invoices WHERE invoice_number LIKE ?",
        (f"INV-{today}-%",),
    ).fetchone()
    seq = row["cnt"] + 1
    return f"INV-{today}-{seq:04d}"


def _get_open_shift(conn) -> Optional[dict]:
    row = conn.execute(
        "SELECT * FROM shifts WHERE status = 'open' AND branch_id = 1 ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return dict(row) if row else None


# ─── Endpoints ────────────────────────────────────────────────

@router.post("/", status_code=status.HTTP_201_CREATED)
def create_invoice(req: CreateInvoiceRequest, user: dict = Depends(get_current_user)):
    if not req.items:
        raise HTTPException(status_code=422, detail="الفاتورة لا تحتوي على أصناف")
    if not req.payments:
        raise HTTPException(status_code=422, detail="لا توجد طريقة دفع")

    conn = get_connection()

    # إعدادات الأعمال
    max_discount_pct = get_setting_int("worker_max_discount_pct", 5)
    allow_negative = get_setting_bool("allow_negative_stock", False)
    allow_below_cost = get_setting_bool("allow_sell_below_cost", False)

    shift = _get_open_shift(conn)

    # ─ التحقق من كل صنف ─────────────────────────────────────
    items_data = []
    subtotal = 0

    for item in req.items:
        variant = conn.execute(
            """
            SELECT v.*, p.name as product_name, p.base_sell_price
            FROM variants v JOIN products p ON v.product_id = p.id
            WHERE v.id = ? AND v.is_active = 1 AND p.is_active = 1
            """,
            (item.variant_id,),
        ).fetchone()

        if not variant:
            raise HTTPException(status_code=404, detail=f"المنتج {item.variant_id} غير موجود")

        v = dict(variant)

        # التحقق من الرصيد
        if v["stock_qty"] < item.qty:
            if not allow_negative:
                if not req.owner_approved:
                    raise InsufficientStockError(
                        f"{v['product_name']} — {v['size']} / {v['color']}"
                    )
            # إذا موافق المالك — نكمل

        # التحقق من سعر البيع
        if item.unit_price < v["sell_price"] * 0.5:
            # سعر أقل من 50% من سعر البيع — مريب جدًا
            raise BusinessRuleError("السعر أقل من الحد الأدنى المسموح")

        # التحقق من البيع تحت التكلفة
        if not allow_below_cost and item.unit_price < v["buy_price"]:
            if not req.owner_approved and user["role"] != "owner":
                raise BusinessRuleError(
                    "سعر البيع أقل من سعر الشراء — يحتاج موافقة المالك",
                    requires_pin=True,
                )

        # التحقق من الخصم
        if item.line_discount > 0 and user["role"] == "worker":
            discount_pct = (item.line_discount / (item.unit_price * item.qty)) * 100
            if discount_pct > max_discount_pct:
                if not req.owner_approved:
                    raise BusinessRuleError(
                        f"الخصم ({discount_pct:.1f}%) أعلى من الحد المسموح ({max_discount_pct}%)",
                        requires_pin=True,
                    )

        line_total = (item.unit_price * item.qty) - item.line_discount
        subtotal += line_total

        items_data.append({
            "variant_id": item.variant_id,
            "qty": item.qty,
            "unit_price": item.unit_price,
            "unit_cost": v["buy_price"],
            "line_discount": item.line_discount,
            "line_total": line_total,
            "stock_qty": v["stock_qty"],
            "product_name": v["product_name"],
            "size": v["size"],
            "color": v["color"],
        })

    # التحقق من خصم الفاتورة الكلي
    if req.invoice_discount > 0 and user["role"] == "worker":
        total_discount_pct = ((req.invoice_discount + sum(i["line_discount"] for i in items_data)) / subtotal) * 100 if subtotal > 0 else 0
        if total_discount_pct > max_discount_pct:
            if not req.owner_approved:
                raise BusinessRuleError(
                    f"إجمالي الخصم ({total_discount_pct:.1f}%) أعلى من الحد المسموح ({max_discount_pct}%)",
                    requires_pin=True,
                )

    total_amount = subtotal - req.invoice_discount
    if total_amount < 0:
        raise BusinessRuleError("الخصم أكبر من إجمالي الفاتورة")

    # التحقق من المدفوع
    total_paid = sum(p.amount for p in req.payments)
    if total_paid < total_amount:
        raise BusinessRuleError(
            f"المبلغ المدفوع ({total_paid}) أقل من إجمالي الفاتورة ({total_amount})"
        )

    # ─ حفظ الفاتورة في transaction ───────────────────────────
    with DB() as conn:
        invoice_number = _next_invoice_number(conn)

        cur = conn.execute(
            """
            INSERT INTO invoices
                (invoice_number, customer_id, user_id, shift_id, subtotal, discount_amount, total_amount, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                invoice_number,
                req.customer_id,
                user["id"],
                shift["id"] if shift else None,
                subtotal,
                req.invoice_discount,
                total_amount,
                req.notes,
            ),
        )
        invoice_id = cur.lastrowid

        # تحديث نقاط العميل إذا وُجد (نقطة لكل 100 جنيه)
        if req.customer_id:
            points_earned = total_amount // 10000  # total_amount is in qirsh
            if points_earned > 0:
                conn.execute(
                    "UPDATE customers SET points = points + ? WHERE id = ?",
                    (points_earned, req.customer_id)
                )

        for item in items_data:
            conn.execute(
                """
                INSERT INTO invoice_items
                    (invoice_id, variant_id, qty, unit_price, unit_cost,
                     line_discount, line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    invoice_id,
                    item["variant_id"],
                    item["qty"],
                    item["unit_price"],
                    item["unit_cost"],
                    item["line_discount"],
                    item["line_total"],
                ),
            )
            # تحديث الرصيد
            new_qty = item["stock_qty"] - item["qty"]
            conn.execute(
                "UPDATE variants SET stock_qty = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (new_qty, item["variant_id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     cost_per_unit, reference_id, reference_type, user_id)
                VALUES (?, 'sale', ?, ?, ?, ?, ?, 'invoice', ?)
                """,
                (
                    item["variant_id"],
                    -item["qty"],
                    item["stock_qty"],
                    new_qty,
                    item["unit_cost"],
                    invoice_id,
                    user["id"],
                ),
            )

        # المدفوعات
        for pay in req.payments:
            conn.execute(
                """
                INSERT INTO payments (invoice_id, payment_type, amount, reference_no)
                VALUES (?, ?, ?, ?)
                """,
                (invoice_id, pay.payment_type, pay.amount, pay.reference_no),
            )

        log_activity(
            user_id=user["id"],
            action="sale",
            entity_type="invoice",
            entity_id=invoice_id,
            details={
                "invoice_number": invoice_number,
                "total": total_amount,
                "items": len(items_data),
            },
        )

    return {
        "invoice_id": invoice_id,
        "invoice_number": invoice_number,
        "total_amount": total_amount,
        "total_paid": total_paid,
        "change": total_paid - total_amount,
        "message": "تم إتمام البيع بنجاح",
    }


@router.get("/{invoice_id}")
def get_invoice(invoice_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    invoice = conn.execute(
        """
        SELECT inv.*, u.full_name as cashier_name
        FROM invoices inv
        JOIN users u ON inv.user_id = u.id
        WHERE inv.id = ?
        """,
        (invoice_id,),
    ).fetchone()

    if not invoice:
        raise HTTPException(status_code=404, detail="الفاتورة غير موجودة")

    items = conn.execute(
        """
        SELECT ii.*, v.barcode, v.size, v.color, p.name as product_name
        FROM invoice_items ii
        JOIN variants v ON ii.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        WHERE ii.invoice_id = ?
        """,
        (invoice_id,),
    ).fetchall()

    payments = conn.execute(
        "SELECT * FROM payments WHERE invoice_id = ?", (invoice_id,)
    ).fetchall()

    result = dict(invoice)
    result["items"] = [dict(i) for i in items]
    result["payments"] = [dict(p) for p in payments]

    # إخفاء سعر الشراء عن العامل
    if user["role"] != "owner":
        for item in result["items"]:
            item.pop("unit_cost", None)

    return result


@router.get("/by-number/{invoice_number}")
def get_invoice_by_number(invoice_number: str, user: dict = Depends(get_current_user)):
    conn = get_connection()
    row = conn.execute(
        "SELECT id FROM invoices WHERE invoice_number = ?", (invoice_number.strip(),)
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="الفاتورة غير موجودة")
    return get_invoice(row["id"], user)


@router.delete("/{invoice_id}")
def cancel_invoice(
    invoice_id: int,
    reason: str,
    owner: dict = Depends(require_owner),
):
    """إلغاء فاتورة — للمالك فقط — يعيد الرصيد"""
    conn = get_connection()
    invoice = conn.execute(
        "SELECT * FROM invoices WHERE id = ?", (invoice_id,)
    ).fetchone()

    if not invoice:
        raise HTTPException(status_code=404, detail="الفاتورة غير موجودة")
    if invoice["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="الفاتورة ملغاة مسبقاً")
    if not reason.strip():
        raise HTTPException(status_code=422, detail="سبب الإلغاء مطلوب")

    items = conn.execute(
        "SELECT * FROM invoice_items WHERE invoice_id = ?", (invoice_id,)
    ).fetchall()

    with DB() as conn:
        conn.execute(
            """
            UPDATE invoices SET
                status = 'cancelled', cancel_reason = ?,
                cancelled_by = ?, cancelled_at = strftime('%Y-%m-%dT%H:%M:%fZ','now')
            WHERE id = ?
            """,
            (reason, owner["id"], invoice_id),
        )
        # إعادة الرصيد
        for item in items:
            current = conn.execute(
                "SELECT stock_qty FROM variants WHERE id = ?", (item["variant_id"],)
            ).fetchone()["stock_qty"]
            new_qty = current + item["qty"]
            conn.execute(
                "UPDATE variants SET stock_qty = ? WHERE id = ?",
                (new_qty, item["variant_id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     reference_id, reference_type, reason, user_id)
                VALUES (?, 'return_in', ?, ?, ?, ?, 'invoice', 'إلغاء فاتورة', ?)
                """,
                (item["variant_id"], item["qty"], current, new_qty, invoice_id, owner["id"]),
            )

        log_activity(
            user_id=owner["id"],
            action="cancel_invoice",
            entity_type="invoice",
            entity_id=invoice_id,
            details={"reason": reason},
        )

    return {"message": "تم إلغاء الفاتورة وإعادة المخزون"}


# ─── الفواتير المعلقة (Hold) ─────────────────────────────────

@router.post("/hold", status_code=201)
def hold_invoice(req: HoldInvoiceRequest, user: dict = Depends(get_current_user)):
    import json
    conn = get_connection()
    shift = _get_open_shift(conn)

    snapshot = {
        "items": [i.model_dump() for i in req.items],
        "label": req.label,
    }

    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO held_invoices (user_id, shift_id, label, snapshot)
            VALUES (?, ?, ?, ?)
            """,
            (user["id"], shift["id"] if shift else None, req.label, json.dumps(snapshot, ensure_ascii=False)),
        )

    return {"hold_id": cur.lastrowid, "message": "تم تعليق الفاتورة"}


@router.get("/hold/list")
def list_held_invoices(user: dict = Depends(get_current_user)):
    conn = get_connection()
    rows = conn.execute(
        "SELECT id, label, created_at FROM held_invoices WHERE user_id = ? ORDER BY created_at DESC",
        (user["id"],),
    ).fetchall()
    return [dict(r) for r in rows]


@router.get("/hold/{hold_id}")
def get_held_invoice(hold_id: int, user: dict = Depends(get_current_user)):
    import json
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM held_invoices WHERE id = ? AND user_id = ?",
        (hold_id, user["id"]),
    ).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="الفاتورة المعلقة غير موجودة")
    result = dict(row)
    result["snapshot"] = json.loads(result["snapshot"])
    return result


@router.delete("/hold/{hold_id}")
def delete_held_invoice(hold_id: int, user: dict = Depends(get_current_user)):
    with DB() as conn:
        conn.execute(
            "DELETE FROM held_invoices WHERE id = ? AND user_id = ?",
            (hold_id, user["id"]),
        )
    return {"message": "تم حذف الفاتورة المعلقة"}
