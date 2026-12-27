"""
Відправка зображення на друк через win32print (pywin32) на будь-який принтер системи.
Не залежить від GUI та processing модулів.
"""

import os
import sys
import tempfile
import subprocess
import threading
import numpy as np
import cv2
from utils.logger import get_logger

# Константи
DEFAULT_JPG_QUALITY = 95
TEMP_FILE_PREFIX = "photoprint_"
TEMP_FILE_SUFFIX = ".jpg"
SHELLEXECUTE_SUCCESS_MIN = 32
TEMP_FILE_DELETE_DELAY_SEC = 5.0
PRINT_SUBPROCESS_TIMEOUT_SEC = 30.0  # максимум на відправку задачі (lp)


def _save_temp_jpg(image: np.ndarray, quality: int = DEFAULT_JPG_QUALITY) -> str:
    """Зберігає зображення у тимчасовий JPG файл. Повертає шлях."""
    fd, path = tempfile.mkstemp(suffix=TEMP_FILE_SUFFIX, prefix=TEMP_FILE_PREFIX)
    os.close(fd)
    try:
        params = [cv2.IMWRITE_JPEG_QUALITY, quality]
        ok, buf = cv2.imencode(TEMP_FILE_SUFFIX, image, params)
        if not ok:
            raise RuntimeError("Не вдалося закодувати зображення у JPG")
        buf.tofile(path)
    except Exception:
        # Не лишаємо сміття на диску, якщо кодування/запис не вдалося
        try:
            os.remove(path)
        except OSError:
            pass
        raise
    return path


def _delayed_remove(path: str, delay: float = TEMP_FILE_DELETE_DELAY_SEC) -> None:
    """Відкладене видалення файлу через delay секунд (для Windows, де файл блокується)."""
    def _remove():
        try:
            if os.path.exists(path):
                os.remove(path)
        except OSError:
            pass
    threading.Timer(delay, _remove).start()


def print_image(image: np.ndarray, printer_name: str = "", jpg_quality: int = DEFAULT_JPG_QUALITY) -> None:
    """
    Відправляє зображення на друк.

    Windows: win32print на заданий принтер; якщо принтер не заданий —
             ShellExecute 'print' (системна асоціація файлу).
    Linux/Mac: lp команда (для розробки/тестування).

    Кидає RuntimeError якщо не вдалося надіслати.
    """
    logger = get_logger(__name__)
    tmp_path = _save_temp_jpg(image, jpg_quality)
    logger.info(f"Відправка на друк: {tmp_path}, принтер: {printer_name or 'за замовчуванням'}")

    try:
        if sys.platform == "win32":
            _print_windows(tmp_path, printer_name)
        else:
            _print_unix(tmp_path, printer_name)
        logger.info("Зображення успішно надіслано на друк")
    finally:
        # Видаляємо тимчасовий файл із затримкою (Windows блокує файл під час друку)
        if sys.platform == "win32":
            _delayed_remove(tmp_path)
        else:
            try:
                os.remove(tmp_path)
            except OSError:
                pass


def _print_windows_win32(path: str, printer_name: str) -> None:
    """
    Друк через win32print/win32ui (надійний, без mspaint).
    Використовує pywin32 для прямого друку зображення на принтер.

    Кидає ImportError якщо pywin32 не встановлено.
    Кидає RuntimeError якщо друк не вдався.
    """
    import win32print
    import win32ui
    from typing import Any
    from PIL import Image, ImageWin

    # Якщо printer_name не задано — використовуємо принтер за замовчуванням
    if not printer_name:
        printer_name = win32print.GetDefaultPrinter()

    hprinter = win32print.OpenPrinter(printer_name)
    hdc: Any = None
    mem_dc: Any = None
    bmp: Any = None
    img = None
    try:
        # win32ui.CreateDC() не має типових стабів у Pylance (повертає None),
        # тому анотуємо як Any, щоб уникнути хибних reportAttributeAccessIssue.
        hdc = win32ui.CreateDC()
        hdc.CreatePrinterDC(printer_name)
        hdc.StartDoc(path)
        hdc.StartPage()

        img = Image.open(path)
        dib = ImageWin.Dib(img)

        # Отримуємо розміри друкованої області (HORZRES=110, VERTRES=111)
        printable_w = hdc.GetDeviceCaps(110)
        printable_h = hdc.GetDeviceCaps(111)

        # Масштабуємо зображення до розміру друкованої області
        scale = min(printable_w / img.width, printable_h / img.height)
        draw_w = int(img.width * scale)
        draw_h = int(img.height * scale)

        # Малюємо зображення в пам'яті
        mem_dc = hdc.CreateCompatibleDC()
        bmp = win32ui.CreateBitmap()
        bmp.CreateCompatibleBitmap(hdc, img.width, img.height)
        mem_dc.SelectObject(bmp)
        dib.draw(mem_dc.GetHandleOutput(), (0, 0, img.width, img.height))

        # Копіюємо на принтер з масштабуванням (SRCCOPY = 0x00CC0020)
        hdc.StretchBlt((0, 0, draw_w, draw_h), mem_dc, (0, 0, img.width, img.height), 0x00CC0020)

        hdc.EndPage()
        hdc.EndDoc()
    finally:
        # Звільняємо всі GDI-ресурси — інакше після кожного друку DC/HBITMAP
        # накопичуються, і програма з часом вичерпує ліміт GDI-об'єктів процесу.
        # Порядок важливий: спочатку DC (він тримає вибраним bmp), потім bmp —
        # інакше DeleteObject для bmp поверне помилку "об'єкт вибрано в DC"
        if mem_dc is not None:
            mem_dc.DeleteDC()
        if bmp is not None:
            bmp.DeleteDC()
        if img is not None:
            img.close()
        if hdc is not None:
            hdc.DeleteDC()
        win32print.ClosePrinter(hprinter)


def _print_windows(path: str, printer_name: str) -> None:
    """
    Друк на Windows через win32print (pywin32) на заданий принтер.

    Якщо принтер не заданий — ShellExecute 'print' (система сама обирає
    программу, пов'язану з файлом).

    mspaint як fallback свідомо НЕ використовується: сучасний Paint ігнорує
    прапорець '/pt' — просто відкриває вікно і не друкує (перевірено на
    Windows 10/11). Замість цього — зрозуміла помилка з переліком принтерів.
    """
    logger = get_logger(__name__)

    if not printer_name:
        # принтер не заданий — делегуємо системі
        import ctypes
        ret = ctypes.windll.shell32.ShellExecuteW(None, "print", path, None, None, 1)
        if ret <= SHELLEXECUTE_SUCCESS_MIN:
            logger.error(f"ShellExecute 'print' повернув код {ret}")
            raise RuntimeError(f"ShellExecute 'print' повернув код {ret}")
        logger.info("Друк через ShellExecute успішний")
        return

    try:
        import win32print
    except ImportError as e:
        logger.error("win32print недоступний — pywin32 не встановлено")
        raise RuntimeError(
            "Друк неможливий: немає pywin32 (win32print).\n"
            "Встановіть pywin32 або, якщо це .exe — перекладіть його у склад збірки."
        ) from e

    # Якщо принтера немає в системі — зрозуміла помилка зі списком доступних,
    # замість незрозумілого коду від win32print
    try:
        items = win32print.EnumPrinters(
            win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS, None, 1
        )
        available = [p[2] for p in items]
    except Exception:
        available = []
    if available and printer_name.casefold() not in {a.casefold() for a in available}:
        logger.error(f"Принтер '{printer_name}' не знайдено. Доступні: {available}")
        raise RuntimeError(
            f"Принтер '{printer_name}' не знайдено.\n"
            f"Доступні принтери: {', '.join(available)}.\n"
            "Оберіть принтер у Налаштуваннях."
        )

    try:
        _print_windows_win32(path, printer_name)
        logger.info("Друк через win32print успішний")
    except Exception as e:
        logger.error(f"win32print не вдалося: {e}", exc_info=True)
        raise RuntimeError(f"Помилка друку: {e}") from e


def _print_unix(path: str, printer_name: str) -> None:
    """Друк на Linux/Mac через lp (для розробки)."""
    logger = get_logger(__name__)
    cmd = ["lp"]
    if printer_name:
        cmd += ["-d", printer_name]
    cmd.append(path)
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True,
            timeout=PRINT_SUBPROCESS_TIMEOUT_SEC,
        )
    except subprocess.TimeoutExpired:
        logger.error(f"lp не відповів за {PRINT_SUBPROCESS_TIMEOUT_SEC} с")
        raise RuntimeError(f"lp не відповів за {int(PRINT_SUBPROCESS_TIMEOUT_SEC)} секунд")
    if result.returncode != 0:
        logger.error(f"lp помилка: {result.stderr}")
        raise RuntimeError(f"lp помилка: {result.stderr}")
