"""
مولّد أوامر ملصقات الباركود — TSPL و ZPL
مقاس الملصق الافتراضي: 40mm × 25mm بدقة 203 DPI
"""
from __future__ import annotations
import math
from pathlib import Path


def _mm_to_dots(mm: float, dpi: int) -> int:
    """تحويل ملليمتر لـ dots (عدد صحيح)"""
    return round(mm * dpi / 25.4)


# ─── TSPL ────────────────────────────────────────────────────

def build_tspl_label(
    product_name: str,
    size: str,
    color: str,
    price: int,               # قروش
    barcode: str,
    label_width_mm: float = 40.0,
    label_height_mm: float = 25.0,
    dpi: int = 203,
    darkness: int = 8,        # 0-15
    copies: int = 1,
    currency_name: str = "جنيه",
    currency_subunit: int = 100,
) -> str:
    """يُرجع أوامر TSPL كـ string (الطابعة تقبل ASCII/UTF-8)"""

    w_dots = _mm_to_dots(label_width_mm, dpi)
    h_dots = _mm_to_dots(label_height_mm, dpi)

    # تحويل السعر
    pounds = price // currency_subunit
    piasters = price % currency_subunit
    price_str = f"{pounds}.{piasters:02d} {currency_name}"

    lines = [
        f"SIZE {label_width_mm} mm, {label_height_mm} mm",
        "GAP 2 mm, 0 mm",
        f"DENSITY {darkness}",
        "DIRECTION 0",
        "CLS",
    ]

    # الباركود — أوامر TSPL الأصلية
    # BARCODE x,y,"type",height,readable,rotation,narrow,wide,"data"
    # Quiet Zone تلقائي في TSPL — نضع الباركود في منتصف العرض
    module_w_dots = max(1, _mm_to_dots(0.25, dpi))  # 0.25mm أضيق خط
    barcode_height = max(30, _mm_to_dots(8, dpi))   # 8mm ارتفاع

    # موضع الباركود
    barcode_x = max(10, _mm_to_dots(2, dpi))
    barcode_y = _mm_to_dots(label_height_mm * 0.35, dpi)

    lines.append(
        f'BARCODE {barcode_x},{barcode_y},"128",'
        f'{barcode_height},1,0,{module_w_dots},{module_w_dots * 2},"{barcode}"'
    )

    # النص — TSPL يدعم UTF-8 في كثير من الموديلات
    # اسم المنتج (سطر علوي)
    text_y = max(2, _mm_to_dots(1, dpi))
    lines.append(f'TEXT {barcode_x},{text_y},"3",0,1,1,"{product_name}"')

    # المقاس واللون
    mid_text_y = max(2, _mm_to_dots(label_height_mm * 0.20, dpi))
    lines.append(f'TEXT {barcode_x},{mid_text_y},"2",0,1,1,"{size} / {color}"')

    # السعر
    price_y = h_dots - _mm_to_dots(4, dpi)
    lines.append(f'TEXT {barcode_x},{price_y},"3",0,1,1,"{price_str}"')

    lines.append(f"PRINT {copies},1")
    lines.append("")  # سطر فارغ نهائي

    return "\r\n".join(lines)


# ─── ZPL ─────────────────────────────────────────────────────

def build_zpl_label(
    product_name: str,
    size: str,
    color: str,
    price: int,
    barcode: str,
    label_width_mm: float = 40.0,
    label_height_mm: float = 25.0,
    dpi: int = 203,
    darkness: int = 20,       # ^MD — 0 to 30
    copies: int = 1,
    currency_name: str = "جنيه",
    currency_subunit: int = 100,
) -> str:
    """يُرجع أوامر ZPL كـ string"""

    w_dots = _mm_to_dots(label_width_mm, dpi)
    h_dots = _mm_to_dots(label_height_mm, dpi)

    pounds = price // currency_subunit
    piasters = price % currency_subunit
    price_str = f"{pounds}.{piasters:02d} {currency_name}"

    module_w = max(1, _mm_to_dots(0.25, dpi))
    barcode_height = max(30, _mm_to_dots(8, dpi))

    barcode_x = _mm_to_dots(2, dpi)
    barcode_y = _mm_to_dots(label_height_mm * 0.40, dpi)

    text1_y = _mm_to_dots(1, dpi)
    text2_y = _mm_to_dots(label_height_mm * 0.22, dpi)
    text3_y = h_dots - _mm_to_dots(5, dpi)

    lines = [
        "^XA",
        f"^MD{darkness}",                              # Darkness
        f"^PW{w_dots}",                                # عرض الملصق
        f"^LL{h_dots}",                                # ارتفاع الملصق
        # اسم المنتج
        f"^FO{barcode_x},{text1_y}^A0N,14,14^FD{product_name}^FS",
        # المقاس واللون
        f"^FO{barcode_x},{text2_y}^A0N,12,12^FD{size} / {color}^FS",
        # الباركود — ^BC: Code 128
        f"^FO{barcode_x},{barcode_y}^BY{module_w}^BCN,{barcode_height},Y,N,N^FD{barcode}^FS",
        # السعر
        f"^FO{barcode_x},{text3_y}^A0N,14,14^FD{price_str}^FS",
        f"^PQ{copies}",
        "^XZ",
    ]

    return "\n".join(lines)


# ─── واجهة موحدة ─────────────────────────────────────────────

def build_label(
    lang: str,  # "TSPL" أو "ZPL"
    product_name: str,
    size: str,
    color: str,
    price: int,
    barcode: str,
    label_width_mm: float = 40.0,
    label_height_mm: float = 25.0,
    dpi: int = 203,
    copies: int = 1,
    currency_name: str = "جنيه",
    currency_subunit: int = 100,
    darkness: int = 8,
) -> bytes:
    if lang.upper() == "ZPL":
        text = build_zpl_label(
            product_name, size, color, price, barcode,
            label_width_mm, label_height_mm, dpi,
            darkness=darkness, copies=copies,
            currency_name=currency_name, currency_subunit=currency_subunit,
        )
    else:
        text = build_tspl_label(
            product_name, size, color, price, barcode,
            label_width_mm, label_height_mm, dpi,
            darkness=darkness, copies=copies,
            currency_name=currency_name, currency_subunit=currency_subunit,
        )
    return text.encode("utf-8")
