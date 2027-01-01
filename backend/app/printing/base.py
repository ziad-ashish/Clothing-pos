"""
واجهة الطباعة الأساسية + Simulator
"""
from __future__ import annotations
import os
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

SIMULATOR_DIR = Path(__file__).parent.parent.parent / "simulator_output"
SIMULATOR_DIR.mkdir(exist_ok=True)


class PrinterBase(ABC):
    """الواجهة المشتركة لكل أنواع الطابعات"""

    @abstractmethod
    def print_raw(self, data: bytes, printer_name: str) -> None:
        """إرسال بيانات خام للطابعة"""
        ...

    @abstractmethod
    def is_available(self, printer_name: str) -> bool:
        """هل الطابعة متاحة؟"""
        ...


class WindowsPrinter(PrinterBase):
    """طباعة Windows Spooler بـ datatype=RAW"""

    def print_raw(self, data: bytes, printer_name: str) -> None:
        try:
            import win32print  # type: ignore
            hprinter = win32print.OpenPrinter(printer_name)
            try:
                job = win32print.StartDocPrinter(hprinter, 1, ("POS Job", None, "RAW"))
                win32print.StartPagePrinter(hprinter)
                win32print.WritePrinter(hprinter, data)
                win32print.EndPagePrinter(hprinter)
                win32print.EndDocPrinter(hprinter)
            finally:
                win32print.ClosePrinter(hprinter)
        except ImportError:
            raise RuntimeError(
                "مكتبة pywin32 غير مثبتة — شغّل: pip install pywin32"
            )

    def is_available(self, printer_name: str) -> bool:
        try:
            import win32print  # type: ignore
            printers = [p[2] for p in win32print.EnumPrinters(
                win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            )]
            return printer_name in printers
        except Exception:
            return False

    @staticmethod
    def list_printers() -> list[str]:
        try:
            import win32print  # type: ignore
            return [p[2] for p in win32print.EnumPrinters(
                win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
            )]
        except Exception:
            return []


class SimulatorPrinter(PrinterBase):
    """يحفظ البيانات في ملفات بدلًا من الإرسال الحقيقي"""

    def print_raw(self, data: bytes, printer_name: str, suffix: str = "bin") -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        safe_name = printer_name.replace(" ", "_").replace("\\", "_")
        filename = SIMULATOR_DIR / f"{safe_name}_{ts}.{suffix}"
        filename.write_bytes(data)

        # أيضًا احفظ كـ hex dump للتشخيص
        hex_file = SIMULATOR_DIR / f"{safe_name}_{ts}.hex.txt"
        hex_file.write_text(data.hex(" "), encoding="utf-8")

    def print_text(self, text: str, printer_name: str, suffix: str = "txt") -> None:
        ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        safe_name = printer_name.replace(" ", "_").replace("\\", "_")
        filename = SIMULATOR_DIR / f"{safe_name}_{ts}.{suffix}"
        filename.write_text(text, encoding="utf-8")

    def is_available(self, printer_name: str) -> bool:
        return True  # الـ simulator دائمًا متاح


def get_printer(simulator: bool = True) -> PrinterBase:
    if simulator:
        return SimulatorPrinter()
    return WindowsPrinter()
