"""
مسارات المرتجعات والاستبدال
"""
from datetime import date, datetime, timezone
from typing import Optional, List

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator

from app.db.database import get_connection, DB
from app.core.security import get_current_user, require_owner
from app.core.exceptions import BusinessRuleError
from app.services.settings_service import get_setting_int, get_setting_bool
from app.services.activity_log_service import log_activity

router = APIRouter(prefix="/returns", tags=["returns"])


# ─── Schemas ─────────────────────────────────────────────────

class ReturnItemInput(BaseModel):
    invoice_item_id: int
    qty: int

    @field_validator("qty")
    @classmethod
    def qty_positive(cls, v):
        if v <= 0:
            raise ValueError("الكمية يجب أن تكون أكبر من صفر")
        return v


class ExchangeItemInput(BaseModel):
    variant_id: int
    qty: int
    unit_price: int


class ReturnRequest(BaseModel):
    original_invoice_id: Optional[int] = None
    return_items: List[ReturnItemInput]
    exchange_items: List[ExchangeItemInput] = []
    owner_approved: bool = False
    approved_by_id: Optional[int] = None
    notes: Optional[str] = None


# ─── Helpers ─────────────────────────────────────────────────

def _check_return_period(invoice_created_at: str, return_days: int) -> bool:
    """هل الإرجاع ضمن المدة المسموحة؟"""
    created = datetime.fromisoformat(invoice_created_at.replace("Z", "+00:00"))
    delta = datetime.now(timezone.utc) - created
    return delta.days <= return_days


# ─── Endpoints ────────────────────────────────────────────────

@router.post("/")
def create_return(req: ReturnRequest, user: dict = Depends(get_current_user)):
    conn = get_connection()

    return_days = get_setting_int("return_days_limit", 14)
    require_pin_no_inv = get_setting_bool("require_pin_for_return_no_invoice", True)

    # ─ مرتجع بدون فاتورة ────────────────────────────────────
    if req.original_invoice_id is None:
        if require_pin_no_inv and not req.owner_approved:
            raise BusinessRuleError(
                "المرتجع بدون فاتورة يحتاج موافقة المالك",
                requires_pin=True,
            )

        # مرتجع بدون فاتورة — لا نتحقق من الكميات
        total_refund = 0
        with DB() as conn:
            cur = conn.execute(
                """
                INSERT INTO returns
                    (user_id, owner_approved, approved_by, return_type, total_refund, notes)
                VALUES (?, 1, ?, 'return', 0, ?)
                """,
                (user["id"], req.approved_by_id, req.notes),
            )
            return_id = cur.lastrowid
            log_activity(user_id=user["id"], action="return", entity_type="return",
                         entity_id=return_id, details={"no_invoice": True})

        return {"return_id": return_id, "total_refund": 0, "message": "تم تسجيل المرتجع"}

    # ─ مرتجع بفاتورة ────────────────────────────────────────
    invoice = conn.execute(
        "SELECT * FROM invoices WHERE id = ?", (req.original_invoice_id,)
    ).fetchone()

    if not invoice:
        raise HTTPException(status_code=404, detail="الفاتورة غير موجودة")
    if invoice["status"] == "cancelled":
        raise HTTPException(status_code=409, detail="الفاتورة ملغاة ولا يمكن إرجاعها")

    # التحقق من المدة
    within_period = _check_return_period(invoice["created_at"], return_days)
    if not within_period and not req.owner_approved:
        raise BusinessRuleError(
            f"انتهت مدة الإرجاع ({return_days} يوم) — يحتاج موافقة المالك",
            requires_pin=True,
        )

    # التحقق من الكميات
    items_data = []
    total_refund = 0

    for ret_item in req.return_items:
        inv_item = conn.execute(
            "SELECT * FROM invoice_items WHERE id = ? AND invoice_id = ?",
            (ret_item.invoice_item_id, req.original_invoice_id),
        ).fetchone()

        if not inv_item:
            raise HTTPException(
                status_code=404,
                detail=f"البند {ret_item.invoice_item_id} غير موجود في الفاتورة",
            )

        max_returnable = inv_item["qty"] - inv_item["returned_qty"]
        if ret_item.qty > max_returnable:
            raise BusinessRuleError(
                f"الكمية المطلوبة للإرجاع ({ret_item.qty}) أكبر من المتاح ({max_returnable})"
            )

        refund = inv_item["unit_price"] * ret_item.qty
        total_refund += refund

        items_data.append({
            "invoice_item_id": ret_item.invoice_item_id,
            "variant_id": inv_item["variant_id"],
            "qty": ret_item.qty,
            "unit_price": inv_item["unit_price"],
            "refund_amount": refund,
            "stock_qty": conn.execute(
                "SELECT stock_qty FROM variants WHERE id = ?", (inv_item["variant_id"],)
            ).fetchone()["stock_qty"],
        })

    # التحقق من الاستبدال
    exchange_data = []
    exchange_total = 0
    for ex in req.exchange_items:
        variant = conn.execute(
            "SELECT * FROM variants WHERE id = ? AND is_active = 1", (ex.variant_id,)
        ).fetchone()
        if not variant:
            raise HTTPException(status_code=404, detail=f"المنتج {ex.variant_id} غير موجود")
        if variant["stock_qty"] < ex.qty:
            raise BusinessRuleError(f"كمية الاستبدال غير متاحة في المخزون")

        line = ex.unit_price * ex.qty
        exchange_total += line
        exchange_data.append({
            "variant_id": ex.variant_id,
            "qty": ex.qty,
            "unit_price": ex.unit_price,
            "line_total": line,
            "stock_qty": variant["stock_qty"],
        })

    net_refund = total_refund - exchange_total
    return_type = "exchange" if exchange_data else "return"

    # ─ حفظ كل شيء في transaction ─────────────────────────────
    with DB() as conn:
        cur = conn.execute(
            """
            INSERT INTO returns
                (original_invoice_id, user_id, owner_approved, approved_by,
                 return_type, total_refund, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                req.original_invoice_id,
                user["id"],
                1 if req.owner_approved else 0,
                req.approved_by_id,
                return_type,
                net_refund,
                req.notes,
            ),
        )
        return_id = cur.lastrowid

        # بنود الإرجاع
        for item in items_data:
            conn.execute(
                """
                INSERT INTO return_items
                    (return_id, invoice_item_id, variant_id, qty, unit_price, refund_amount)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (return_id, item["invoice_item_id"], item["variant_id"],
                 item["qty"], item["unit_price"], item["refund_amount"]),
            )
            # تحديث returned_qty في invoice_items
            conn.execute(
                "UPDATE invoice_items SET returned_qty = returned_qty + ? WHERE id = ?",
                (item["qty"], item["invoice_item_id"]),
            )
            # إعادة للمخزون
            new_qty = item["stock_qty"] + item["qty"]
            conn.execute(
                "UPDATE variants SET stock_qty = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (new_qty, item["variant_id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     reference_id, reference_type, reason, user_id)
                VALUES (?, 'return_in', ?, ?, ?, ?, 'return', 'مرتجع', ?)
                """,
                (item["variant_id"], item["qty"], item["stock_qty"], new_qty,
                 return_id, user["id"]),
            )

        # بنود الاستبدال
        for ex in exchange_data:
            conn.execute(
                """
                INSERT INTO exchange_items
                    (return_id, variant_id, qty, unit_price, line_total)
                VALUES (?, ?, ?, ?, ?)
                """,
                (return_id, ex["variant_id"], ex["qty"],
                 ex["unit_price"], ex["line_total"]),
            )
            new_qty = ex["stock_qty"] - ex["qty"]
            conn.execute(
                "UPDATE variants SET stock_qty = ?, updated_at = strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id = ?",
                (new_qty, ex["variant_id"]),
            )
            conn.execute(
                """
                INSERT INTO stock_movements
                    (variant_id, movement_type, qty_change, qty_before, qty_after,
                     reference_id, reference_type, reason, user_id)
                VALUES (?, 'exchange_out', ?, ?, ?, ?, 'return', 'استبدال', ?)
                """,
                (ex["variant_id"], -ex["qty"], ex["stock_qty"], new_qty,
                 return_id, user["id"]),
            )

        # تحديث حالة الفاتورة الأصلية
        all_items = conn.execute(
            "SELECT qty, returned_qty FROM invoice_items WHERE invoice_id = ?",
            (req.original_invoice_id,),
        ).fetchall()
        fully_returned = all(i["qty"] == i["returned_qty"] for i in all_items)
        new_status = "returned" if fully_returned else "partially_returned"
        conn.execute(
            "UPDATE invoices SET status = ? WHERE id = ?",
            (new_status, req.original_invoice_id),
        )

        log_activity(
            user_id=user["id"],
            action="return",
            entity_type="return",
            entity_id=return_id,
            details={
                "invoice_id": req.original_invoice_id,
                "refund": net_refund,
                "type": return_type,
            },
        )

    return {
        "return_id": return_id,
        "return_type": return_type,
        "total_refund": total_refund,
        "exchange_total": exchange_total,
        "net_refund": net_refund,
        "message": "تم تسجيل المرتجع بنجاح",
    }


@router.get("/{return_id}")
def get_return(return_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    ret = conn.execute("SELECT * FROM returns WHERE id = ?", (return_id,)).fetchone()
    if not ret:
        raise HTTPException(status_code=404, detail="المرتجع غير موجود")

    items = conn.execute(
        """
        SELECT ri.*, v.barcode, v.size, v.color, p.name as product_name
        FROM return_items ri
        JOIN variants v ON ri.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        WHERE ri.return_id = ?
        """,
        (return_id,),
    ).fetchall()

    ex_items = conn.execute(
        """
        SELECT ei.*, v.barcode, v.size, v.color, p.name as product_name
        FROM exchange_items ei
        JOIN variants v ON ei.variant_id = v.id
        JOIN products p ON v.product_id = p.id
        WHERE ei.return_id = ?
        """,
        (return_id,),
    ).fetchall()

    result = dict(ret)
    result["items"] = [dict(i) for i in items]
    result["exchange_items"] = [dict(e) for e in ex_items]
    return result
