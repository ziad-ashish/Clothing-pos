"""
معالجة النص العربي — Reshaping + BiDi + رسم بـ Pillow
"""
from __future__ import annotations
from pathlib import Path
from typing import Optional
import io

FONTS_DIR = Path(__file__).parent.parent.parent / "fonts"

# أسماء الخطوط المتوقعة (يُوضَع الملف في مجلد fonts/)
ARABIC_FONT_CANDIDATES = [
    "NotoNaskhArabic-Regular.ttf",
    "Amiri-Regular.ttf",
    "Cairo-Regular.ttf",
    "arial.ttf",
]


def _find_font(size: int = 16):
    """يبحث عن خط عربي متاح"""
    from PIL import ImageFont  # type: ignore

    for name in ARABIC_FONT_CANDIDATES:
        path = FONTS_DIR / name
        if path.exists():
            return ImageFont.truetype(str(path), size)

    # fallback — الخط الافتراضي (لن يدعم العربي بشكل صحيح لكن لن يكسر البرنامج)
    return ImageFont.load_default()


def _shape_arabic(text: str) -> str:
    """
    تشكيل وترتيب النص العربي.
    يستخدم arabic_reshaper + bidi إذا كانا مثبتَين.
    """
    try:
        import arabic_reshaper  # type: ignore
        from bidi.algorithm import get_display  # type: ignore

        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except ImportError:
        # إذا لم تكن المكتبات مثبتة — نُرجع النص كما هو (سيظهر بشكل خاطئ)
        return text


def render_arabic_text_to_image(
    text: str,
    font_size: int = 16,
    max_width_px: int = 560,  # ~80mm بـ 203dpi
    padding: int = 4,
) -> bytes:
    """
    يرسم النص العربي ويُرجعه كـ PNG bytes.
    يُستخدم لتضمينه في ESC/POS كـ raster image.
    """
    from PIL import Image, ImageDraw  # type: ignore

    shaped = _shape_arabic(text)
    font = _find_font(font_size)

    # احسب الحجم المطلوب
    dummy = Image.new("1", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), shaped, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]

    width = min(text_w + padding * 2, max_width_px)
    height = text_h + padding * 2

    img = Image.new("1", (width, height), 1)  # 1=أبيض
    draw = ImageDraw.Draw(img)
    # اطبع من اليمين
    x = width - text_w - padding
    draw.text((x, padding), shaped, font=font, fill=0)  # 0=أسود

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def render_arabic_line_1bit(
    text: str,
    font_size: int = 16,
    width_px: int = 576,   # 80mm * (203/25.4) ≈ 640 — نأخذ 576 كمضاعف 8
) -> tuple[bytes, int, int]:
    """
    يُرجع (pixel_data_1bpp, width_bytes, height) جاهز لـ GS v 0 في ESC/POS.
    الـ width يجب أن يكون مضاعف 8.
    """
    from PIL import Image, ImageDraw  # type: ignore

    # اجعل العرض مضاعف 8
    width_px = (width_px // 8) * 8

    shaped = _shape_arabic(text)
    font = _find_font(font_size)

    dummy = Image.new("1", (1, 1))
    draw = ImageDraw.Draw(dummy)
    bbox = draw.textbbox((0, 0), shaped, font=font)
    text_h = bbox[3] - bbox[1]
    height = text_h + 4

    img = Image.new("1", (width_px, height), 1)
    draw = ImageDraw.Draw(img)
    text_w = bbox[2] - bbox[0]
    x = max(0, width_px - text_w - 2)
    draw.text((x, 2), shaped, font=font, fill=0)

    # تحويل لـ bytes
    raw = img.tobytes()
    width_bytes = width_px // 8
    return raw, width_bytes, height
