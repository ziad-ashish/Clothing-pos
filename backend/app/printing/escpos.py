"""
مولّد أوامر ESC/POS لطابعة الفواتير 80mm
"""
from __future__ import annotations
import struct
from typing import Optional

# ─── ثوابت ESC/POS ───────────────────────────────────────────
ESC = b"\x1b"
GS = b"\x1d"
LF = b"\x0a"
CR = b"\x0d"
NUL = b"\x00"

INIT = ESC + b"@"                      # تهيئة الطابعة
ALIGN_LEFT = ESC + b"a\x00"
ALIGN_CENTER = ESC + b"a\x01"
ALIGN_RIGHT = ESC + b"a\x02"
BOLD_ON = ESC + b"E\x01"
BOLD_OFF = ESC + b"E\x00"
DOUBLE_HEIGHT_ON = ESC + b"!\x10"
DOUBLE_WIDTH_ON = ESC + b"!\x20"
NORMAL_TEXT = ESC + b"!\x00"
UNDERLINE_ON = ESC + b"-\x01"
UNDERLINE_OFF = ESC + b"-\x00"
CUT_PAPER = GS + b"V\x41\x03"          # قص جزئي
FEED_LINES = lambda n: ESC + b"d" + bytes([n])


def _code128(data: str) -> bytes:
    """
    باركود Code 128 بأوامر ESC/POS الأصلية.
    صيغة: GS k 73 n {B d1..dn
    n = طول البيانات + 2 (للـ {B prefix)
    """
    payload = b"{B" + data.encode("ascii")
    n = len(payload)
    if n > 255:
        raise ValueError("بيانات الباركود أطول من 255 حرف")
    return GS + b"k\x49" + bytes([n]) + payload


def _raster_image(pixel_data: bytes, width_bytes: int, height: int) -> bytes:
    """
    إرسال صورة raster بـ GS v 0.
    pixel_data: بيانات 1bpp، كل بكسل 1 = أبيض، 0 = أسود
    """
    xl = width_bytes & 0xFF
    xh = (width_bytes >> 8) & 0xFF
    yl = height & 0xFF
    yh = (height >> 8) & 0xFF
    return GS + b"v\x30\x00" + bytes([xl, xh, yl, yh]) + pixel_data


class ReceiptBuilder:
    """
    بناء فاتورة ESC/POS خطوة خطوة.
    كل الأرقام بالقروش — التحويل للعرض هنا فقط.
    """

    def __init__(self, width_chars: int = 42, currency_subunit: int = 100):
        self._buf = bytearray()
        self.width = width_chars
        self.subunit = currency_subunit
        self._buf += INIT

    def _fmt_money(self, amount_piasters: int) -> str:
        """تحويل القروش للعرض: 1500 → 15.00"""
        pounds = amount_piasters // self.subunit
        piasters = amount_piasters % self.subunit
        return f"{pounds:,}.{piasters:02d}"

    def _arabic_raster(self, text: str, font_size: int = 16) -> bytes:
        from app.printing.arabic_text import render_arabic_line_1bit
        pixel_data, width_bytes, height = render_arabic_line_1bit(text, font_size)
        return _raster_image(pixel_data, width_bytes, height)

    def center(self) -> "ReceiptBuilder":
        self._buf += ALIGN_CENTER
        return self

    def right(self) -> "ReceiptBuilder":
        self._buf += ALIGN_RIGHT
        return self

    def left(self) -> "ReceiptBuilder":
        self._buf += ALIGN_LEFT
        return self

    def bold(self, on: bool = True) -> "ReceiptBuilder":
        self._buf += BOLD_ON if on else BOLD_OFF
        return self

    def normal(self) -> "ReceiptBuilder":
        self._buf += NORMAL_TEXT + BOLD_OFF + ALIGN_LEFT
        return self

    def arabic(self, text: str, font_size: int = 16) -> "ReceiptBuilder":
        """طباعة سطر عربي كـ raster image"""
        self._buf += ALIGN_RIGHT
        self._buf += self._arabic_raster(text, font_size)
        self._buf += LF
        return self

    def line(self, text: str = "") -> "ReceiptBuilder":
        """سطر ASCII عادي"""
        self._buf += (text + "\n").encode("ascii", errors="replace")
        return self

    def separator(self, char: str = "-") -> "ReceiptBuilder":
        self._buf += (char * self.width + "\n").encode("ascii")
        return self

    def two_columns(self, left: str, right: str) -> "ReceiptBuilder":
        """سطر بعمودين: نص يسار + نص يمين"""
        space = self.width - len(left) - len(right)
        if space < 1:
            space = 1
        text = left + " " * space + right + "\n"
        self._buf += text.encode("ascii", errors="replace")
        return self

    def barcode_128(self, data: str, height: int = 80, module_width: int = 2) -> "ReceiptBuilder":
        """
        باركود Code 128.
        module_width: عرض أضيق خط بالـ dots (عدد صحيح).
        Quiet Zone = 10 * module_width من كل جانب.
        """
        # ضبط عرض الـ module (1-6 dots)
        mw = max(1, min(6, module_width))
        self._buf += GS + b"w" + bytes([mw])
        # ضبط الارتفاع
        self._buf += GS + b"h" + bytes([height])
        # Human Readable Text تحت الباركود
        self._buf += GS + b"H\x02"
        self._buf += ALIGN_CENTER
        self._buf += _code128(data)
        self._buf += LF
        return self

    def feed(self, lines: int = 1) -> "ReceiptBuilder":
        self._buf += FEED_LINES(lines)
        return self

    def cut(self) -> "ReceiptBuilder":
        self._buf += CUT_PAPER
        return self

    def build(self) -> bytes:
        return bytes(self._buf)


def build_invoice_receipt(
    invoice: dict,
    items: list[dict],
    payments: list[dict],
    shop_name: str = "Smart System",
    shop_address: str = "",
    shop_phone: str = "",
    currency_name: str = "جنيه",
    currency_subunit: int = 100,
    width_chars: int = 42,
) -> bytes:
    """
    يبني فاتورة ESC/POS كاملة.
    يُرجع bytes جاهزة للإرسال للطابعة.
    """
    b = ReceiptBuilder(width_chars, currency_subunit)

    # ─ رأس الفاتورة ──────────────────────────────────────────
    b.center().bold()
    b.arabic(shop_name, font_size=22)
    b.normal()
    if shop_address:
        b.arabic(shop_address, font_size=14)
    if shop_phone:
        b.arabic(f"تليفون: {shop_phone}", font_size=14)
    b.separator("=")

    # رقم الفاتورة والتاريخ
    b.two_columns("Invoice:", invoice.get("invoice_number", ""))
    b.two_columns("Cashier:", invoice.get("cashier_name", ""))
    b.two_columns("Date:", invoice.get("created_at", "")[:19].replace("T", " "))
    b.separator("-")

    # ─ البنود ────────────────────────────────────────────────
    b.right().arabic("الصنف   المقاس   اللون   الكمية   السعر", font_size=14)
    b.separator("-")

    for item in items:
        name = item.get("product_name", "")
        size = item.get("size", "")
        color = item.get("color", "")
        qty = item.get("qty", 1)
        price = item.get("unit_price", 0)
        total = item.get("line_total", price * qty)

        # السطر العربي
        line_text = f"{name} | {size} / {color}  x{qty}"
        b.arabic(line_text, font_size=13)

        # السعر بـ ASCII
        price_str = b._fmt_money(price)
        total_str = b._fmt_money(total)
        b.right().line(f"  {price_str} x {qty} = {total_str}")

        if item.get("line_discount", 0) > 0:
            disc_str = b._fmt_money(item["line_discount"])
            b.right().line(f"  Discount: -{disc_str}")

    b.separator("-")

    # ─ المجاميع ──────────────────────────────────────────────
    b.two_columns("Subtotal:", b._fmt_money(invoice.get("subtotal", 0)))
    if invoice.get("discount_amount", 0) > 0:
        b.two_columns("Discount:", f"-{b._fmt_money(invoice['discount_amount'])}")
    b.bold().two_columns(f"TOTAL ({currency_name}):", b._fmt_money(invoice.get("total_amount", 0)))
    b.normal()
    b.separator("-")

    # ─ طرق الدفع ─────────────────────────────────────────────
    payment_labels = {"cash": "Cash", "card": "Card/Visa", "wallet": "Wallet"}
    for pay in payments:
        label = payment_labels.get(pay.get("payment_type", ""), pay.get("payment_type", ""))
        b.two_columns(f"  {label}:", b._fmt_money(pay.get("amount", 0)))

    total_paid = sum(p.get("amount", 0) for p in payments)
    change = total_paid - invoice.get("total_amount", 0)
    if change > 0:
        b.two_columns("Change:", b._fmt_money(change))

    b.separator("=")

    # ─ ذيل الفاتورة ──────────────────────────────────────────
    b.center()
    b.arabic("شكراً لتعاملكم معنا", font_size=16)
    b.arabic("يُقبَل الاستبدال والإرجاع خلال 14 يوم", font_size=12)
    b.feed(3).cut()

    return b.build()
