"""
استثناءات مخصصة للتطبيق
"""
from fastapi import HTTPException, status


class NotFoundError(HTTPException):
    def __init__(self, detail: str = "العنصر غير موجود"):
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, detail=detail)


class ValidationError(HTTPException):
    def __init__(self, detail: str):
        super().__init__(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=detail)


class ForbiddenError(HTTPException):
    def __init__(self, detail: str = "غير مصرح بهذه العملية"):
        super().__init__(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


class BusinessRuleError(HTTPException):
    """خطأ في قواعد العمل — يُعرض للمستخدم مباشرة"""
    def __init__(self, detail: str, requires_pin: bool = False):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail=detail,
            headers={"X-Requires-PIN": "1" if requires_pin else "0"},
        )


class InsufficientStockError(BusinessRuleError):
    def __init__(self, variant_name: str = ""):
        msg = f"الكمية غير كافية في المخزون"
        if variant_name:
            msg += f" ({variant_name})"
        super().__init__(detail=msg, requires_pin=True)
