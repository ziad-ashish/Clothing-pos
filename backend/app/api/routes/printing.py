"""
مسارات الطباعة: فواتير، ملصقات، اختبار
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.db.database import get_connection
from app.core.security import get_current_user, require_owner
from app.services.settings_service import (
    get_setting, get_setting_int, get_setting_bool
)
from app.printing.base import get_printer, SimulatorPrinter, WindowsPrinter

router = APIRouter(prefix="/printing", tags=["printing"])


def _get_printer_config():
    return {
        "simulator": get_setting_bool("printer_simulator", True),
        "receipt_printer": get_setting("receipt_printer_name"),
        "receipt_width_mm": get_setting_int("receipt_printer_width_mm", 80),
        "receipt_dpi": get_setting_int("receipt_printer_dpi", 203),
        "label_printer": get_setting("label_printer_name"),
        "label_lang": get_setting("label_printer_lang", "TSPL"),
        "label_dpi": get_setting_int("label_printer_dpi", 203),
        "label_width_mm": get_setting_int("label_width_mm", 40),
        "label_height_mm": get_setting_int("label_height_mm", 25),
        "shop_name": get_setting("shop_name", "Smart System"),
        "shop_address": get_setting("shop_address"),
        "shop_phone": get_setting("shop_phone"),
        "currency_name": get_setting("currency_name", "جنيه"),
        "currency_subunit": get_setting_int("currency_subunit", 100),
    }


# ─── طباعة فاتورة ────────────────────────────────────────────

@router.post("/receipt/{invoice_id}")
def print_receipt(invoice_id: int, user: dict = Depends(get_current_user)):
    conn = get_connection()
    invoice = conn.execute(
        """
        SELECT inv.*, u.full_name as cashier_name
        FROM invoices inv JOIN users u ON inv.user_id = u.id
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

    cfg = _get_printer_config()

    from app.printing.escpos import build_invoice_receipt
    receipt_bytes = build_invoice_receipt(
        invoice=dict(invoice),
        items=[dict(i) for i in items],
        payments=[dict(p) for p in payments],
        shop_name=cfg["shop_name"],
        shop_address=cfg["shop_address"],
        shop_phone=cfg["shop_phone"],
        currency_name=cfg["currency_name"],
        currency_subunit=cfg["currency_subunit"],
    )

    printer = get_printer(cfg["simulator"])
    if cfg["simulator"]:
        printer.print_raw(receipt_bytes, "receipt_printer", suffix="escpos")
    else:
        if not cfg["receipt_printer"]:
            raise HTTPException(status_code=400, detail="لم يتم اختيار طابعة الفواتير من الإعدادات")
        printer.print_raw(receipt_bytes, cfg["receipt_printer"])

    return {
        "message": "تم إرسال الفاتورة للطابعة" + (" (محاكاة)" if cfg["simulator"] else ""),
        "simulator": cfg["simulator"],
    }


# ─── طباعة ملصقات ────────────────────────────────────────────

class PrintLabelsRequest(BaseModel):
    variant_ids: List[int]
    copies_per_variant: int = 1


@router.post("/labels")
def print_labels(req: PrintLabelsRequest, owner: dict = Depends(require_owner)):
    if not req.variant_ids:
        raise HTTPException(status_code=422, detail="لا توجد أصناف محددة")

    conn = get_connection()
    cfg = _get_printer_config()

    from app.printing.label import build_label

    all_commands = bytearray()

    for vid in req.variant_ids:
        row = conn.execute(
            """
            SELECT v.*, p.name as product_name
            FROM variants v JOIN products p ON v.product_id = p.id
            WHERE v.id = ? AND v.is_active = 1
            """,
            (vid,),
        ).fetchone()
        if not row:
            continue

        label_bytes = build_label(
            lang=cfg["label_lang"],
            product_name=row["product_name"],
            size=row["size"],
            color=row["color"],
            price=row["sell_price"],
            barcode=row["barcode"],
            label_width_mm=cfg["label_width_mm"],
            label_height_mm=cfg["label_height_mm"],
            dpi=cfg["label_dpi"],
            copies=req.copies_per_variant,
            currency_name=cfg["currency_name"],
            currency_subunit=cfg["currency_subunit"],
        )
        all_commands += label_bytes

    printer = get_printer(cfg["simulator"])
    suffix = cfg["label_lang"].lower()

    if cfg["simulator"]:
        printer.print_raw(bytes(all_commands), "label_printer", suffix=suffix)
    else:
        if not cfg["label_printer"]:
            raise HTTPException(status_code=400, detail="لم يتم اختيار طابعة الملصقات من الإعدادات")
        printer.print_raw(bytes(all_commands), cfg["label_printer"])

    return {
        "message": f"تم إرسال {len(req.variant_ids)} ملصق للطابعة" + (" (محاكاة)" if cfg["simulator"] else ""),
        "simulator": cfg["simulator"],
        "count": len(req.variant_ids),
    }


# ─── قائمة الطابعات ─────────────────────────────────────────

@router.get("/printers")
def list_printers(owner: dict = Depends(require_owner)):
    try:
        printers = WindowsPrinter.list_printers()
    except Exception:
        printers = []
    return {"printers": printers, "message": "قائمة الطابعات المثبتة"}


# ─── طباعة تجريبية ───────────────────────────────────────────

@router.post("/test-receipt")
def test_receipt(owner: dict = Depends(require_owner)):
    """طباعة فاتورة تجريبية للتحقق من إعداد الطابعة"""
    cfg = _get_printer_config()

    from app.printing.escpos import build_invoice_receipt
    receipt_bytes = build_invoice_receipt(
        invoice={
            "invoice_number": "INV-TEST-0001",
            "cashier_name": "اختبار",
            "created_at": "2027-01-01T12:00:00Z",
            "subtotal": 25000,
            "discount_amount": 0,
            "total_amount": 25000,
        },
        items=[{
            "product_name": "بنطلون جينز",
            "size": "L",
            "color": "أزرق",
            "qty": 1,
            "unit_price": 25000,
            "line_discount": 0,
            "line_total": 25000,
        }],
        payments=[{"payment_type": "cash", "amount": 30000}],
        shop_name=cfg["shop_name"],
        shop_address=cfg["shop_address"],
        shop_phone=cfg["shop_phone"],
        currency_name=cfg["currency_name"],
        currency_subunit=cfg["currency_subunit"],
    )

    printer = get_printer(cfg["simulator"])
    if cfg["simulator"]:
        printer.print_raw(receipt_bytes, "receipt_printer_TEST", suffix="escpos")
    else:
        if not cfg["receipt_printer"]:
            raise HTTPException(status_code=400, detail="لم يتم اختيار طابعة الفواتير")
        printer.print_raw(receipt_bytes, cfg["receipt_printer"])

    return {"message": "تم إرسال فاتورة تجريبية", "simulator": cfg["simulator"]}


@router.post("/test-label")
def test_label(owner: dict = Depends(require_owner)):
    """طباعة ملصق تجريبي"""
    cfg = _get_printer_config()

    from app.printing.label import build_label
    label_bytes = build_label(
        lang=cfg["label_lang"],
        product_name="بنطلون جينز",
        size="L",
        color="أزرق",
        price=25000,
        barcode="BR1-TEST0001",
        label_width_mm=cfg["label_width_mm"],
        label_height_mm=cfg["label_height_mm"],
        dpi=cfg["label_dpi"],
        copies=1,
        currency_name=cfg["currency_name"],
        currency_subunit=cfg["currency_subunit"],
    )

    printer = get_printer(cfg["simulator"])
    suffix = cfg["label_lang"].lower()

    if cfg["simulator"]:
        printer.print_raw(label_bytes, "label_printer_TEST", suffix=suffix)
    else:
        if not cfg["label_printer"]:
            raise HTTPException(status_code=400, detail="لم يتم اختيار طابعة الملصقات")
        printer.print_raw(label_bytes, cfg["label_printer"])

    return {
        "message": f"تم إرسال ملصق تجريبي ({cfg['label_lang']})",
        "simulator": cfg["simulator"],
    }
