"""
Unit-тести для core/printer.py: основний шлях друку win32print і чіткі
помилки (mspaint-фолбек прибраний — сучасний Paint ігнорує /pt і не друкує).
"""

import os
import types
import cv2
import numpy as np
import pytest
from unittest.mock import patch, MagicMock

from core.printer import (
    _save_temp_jpg,
    _print_windows,
    _print_windows_win32,
    _print_unix,
    print_image,
)


# ============================================================
# Тест 1: _save_temp_jpg
# ============================================================

class TestSaveTempJpg:
    """Перевірка збереження тимчасового JPG."""

    def test_returns_path(self):
        """Повертає шлях до файлу."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        path = _save_temp_jpg(img)
        assert path.endswith(".jpg")
        assert os.path.basename(path).startswith("photoprint_")

    def test_file_exists(self):
        """Файл створюється на диску."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        path = _save_temp_jpg(img)
        assert os.path.exists(path)
        os.remove(path)

    def test_quality_param(self):
        """Якість передається в cv2.imencode."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        with patch("cv2.imencode") as mock_imencode:
            mock_imencode.return_value = (True, np.frombuffer(b"test", dtype=np.uint8))
            _save_temp_jpg(img, quality=80)
            mock_imencode.assert_called_once()
            args = mock_imencode.call_args[0]
            # args[0] = суфікс, args[1] = image, args[2] = params
            assert args[2][0] == cv2.IMWRITE_JPEG_QUALITY
            assert args[2][1] == 80


# ============================================================
# Тест 2: _print_windows_win32 — ImportError коли pywin32 немає
# ============================================================

class TestPrintWindowsWin32:
    """Перевірка _print_windows_win32."""

    def test_import_error_when_pywin32_missing(self):
        """Коли pywin32 не встановлено — кидає ImportError."""
        with patch.dict("sys.modules", {"win32print": None, "win32ui": None}):
            with pytest.raises(ImportError):
                _print_windows_win32("test.jpg", "Printer")


# ============================================================
# Тест 2b: _print_windows_win32 — GDI-потік з фейковими win32-модулями
#
# Регресія: StretchBlt через win32ui.CDC (хибний сигнал — "function takes
# exactly 6 arguments (4 given)") та bmp.DeleteDC() (у bitmap немає такого
# методу) — друк завжди падав в виключення. Тепер зображення малюється
# прямо на принтер-DC через PIL. Фейк свідомо НЕ має StretchBlt/
# CreateCompatibleDC — старий код повернеться, і тест впаде з AttributeError.
# ============================================================

def _fake_gdi_env(img_wh=(100, 50), printable=(800, 600), fail_on=None):
    """Фейкові модулі win32print/win32ui/win32con/PIL + запис викликів.

    img_wh — (ширина, висота) "відкритого" зображення; printable — (w, h)
    друкованої області, яку повертає GetDeviceCaps; fail_on — ім'я методу
    DC, що кидає виключення (перевірка cleanup у finally).
    """
    rec = {
        "dc_calls": [],
        "caps_asked": [],
        "print_opened": [],
        "print_closed": [],
        "img_closed": False,
        "dib_draw": None,
    }

    class FakeCdc:
        def _call(self, name):
            rec["dc_calls"].append(name)
            if fail_on == name:
                raise RuntimeError(f"fake: {name} failed")

        def CreatePrinterDC(self, name):
            self._call("CreatePrinterDC")

        def StartDoc(self, doc):
            self._call("StartDoc")

        def StartPage(self):
            self._call("StartPage")

        def GetDeviceCaps(self, cap):
            rec["dc_calls"].append("GetDeviceCaps")
            rec["caps_asked"].append(cap)
            if fail_on == "GetDeviceCaps":
                raise RuntimeError("fake: GetDeviceCaps failed")
            w, h = printable
            return w if cap == 8 else h   # HORZRES=8, VERTRES=10

        def GetHandleOutput(self):
            rec["dc_calls"].append("GetHandleOutput")
            return 0xABCDEF

        def EndPage(self):
            self._call("EndPage")

        def EndDoc(self):
            self._call("EndDoc")

        def DeleteDC(self):
            rec["dc_calls"].append("DeleteDC")

    class FakeImage:
        width, height = img_wh

        def close(self):
            rec["img_closed"] = True

    class FakeDib:
        def __init__(self, img):
            pass

        def draw(self, handle, rect):
            rec["dib_draw"] = (handle, rect)

    fake_pil = types.ModuleType("PIL")
    fake_pil.Image = types.ModuleType("PIL.Image")
    fake_pil.Image.open = lambda path: FakeImage()
    fake_pil.ImageWin = types.ModuleType("PIL.ImageWin")
    fake_pil.ImageWin.Dib = FakeDib

    fake_win32ui = types.ModuleType("win32ui")
    fake_win32ui.CreateDC = lambda: FakeCdc()

    fake_win32con = types.ModuleType("win32con")
    fake_win32con.HORZRES = 8    # сталі Win32 (перевірено: win32con.HORZRES == 8)
    fake_win32con.VERTRES = 10

    def _open_printer(name):
        rec["print_opened"].append(name)
        return "HANDLE"

    fake_win32print = types.ModuleType("win32print")
    fake_win32print.GetDefaultPrinter = lambda: "DefaultPrinter"
    fake_win32print.OpenPrinter = _open_printer
    fake_win32print.ClosePrinter = lambda h: rec["print_closed"].append(h)

    modules = {
        "win32print": fake_win32print,
        "win32ui": fake_win32ui,
        "win32con": fake_win32con,
        "PIL": fake_pil,
        "PIL.Image": fake_pil.Image,
        "PIL.ImageWin": fake_pil.ImageWin,
    }
    return modules, rec


class TestPrintWindowsWin32GdiFlow:
    """Шлях успіху з фейковими модулями: послідовність викликів GDI,
    масштабування із збереженням пропорцій, звільнення ресурсів."""

    def test_success_flow_and_scaling(self):
        modules, rec = _fake_gdi_env(img_wh=(100, 50), printable=(800, 600))
        with patch.dict("sys.modules", modules):
            _print_windows_win32("test.jpg", "Printer")

        # Точна послідовність: нічого зайвого (ані mem-DC, ані bitmap, ані StretchBlt)
        assert rec["dc_calls"] == [
            "CreatePrinterDC", "StartDoc", "StartPage",
            "GetDeviceCaps", "GetDeviceCaps", "GetHandleOutput",
            "EndPage", "EndDoc", "DeleteDC",
        ]
        # Друкована область — HORZRES(8)/VERTRES(10), не фізична сторінка (110/111)
        assert rec["caps_asked"] == [8, 10]
        # 100x50 на 800x600: scale=8, пропорції збережено -> 800x400
        handle, rect = rec["dib_draw"]
        assert handle == 0xABCDEF
        assert rect == (0, 0, 800, 400)
        #_handle принтера відкрито й закрито, зображення закрито
        assert rec["print_opened"] == ["Printer"]
        assert rec["print_closed"] == ["HANDLE"]
        assert rec["img_closed"] is True

    def test_portrait_image_fits_height(self):
        modules, rec = _fake_gdi_env(img_wh=(50, 100), printable=(800, 600))
        with patch.dict("sys.modules", modules):
            _print_windows_win32("test.jpg", "Printer")
        _handle, rect = rec["dib_draw"]
        # scale = min(800/50, 600/100) = 6 -> 300x600 (вписується по висоті)
        assert rect == (0, 0, 300, 600)

    def test_empty_printer_name_uses_default(self):
        modules, rec = _fake_gdi_env()
        with patch.dict("sys.modules", modules):
            _print_windows_win32("test.jpg", "")
        assert rec["print_opened"] == ["DefaultPrinter"]

    def test_error_still_cleans_up(self):
        modules, rec = _fake_gdi_env(fail_on="EndDoc")
        with patch.dict("sys.modules", modules):
            with pytest.raises(RuntimeError):
                _print_windows_win32("test.jpg", "Printer")
        # finally: зображення, DC і handle принтера звільнені попри помилку
        assert rec["img_closed"] is True
        assert rec["dc_calls"][-1] == "DeleteDC"
        assert rec["print_closed"] == ["HANDLE"]


# ============================================================
# Тест 3: _print_windows — win32print як основний шлях, зрозумілі помилки
# ============================================================

class TestPrintWindows:
    """Перевірка _print_windows: mspaint-фолбек прибраний (ламає друк),
    замість нього — чіткі помилки зі списком доступних принтерів."""

    def _printers(self, *names):
        """Мок EnumPrinters (рівень 1: елемент [2] — ім'я принтера)."""
        return [(0, f"{n},", n, "") for n in names]

    def test_win32print_success(self):
        """Якщо принтер існує — друк іде через win32print."""
        with patch("core.printer._print_windows_win32") as mock_win32, \
                patch("win32print.EnumPrinters", return_value=self._printers("Printer")):
            _print_windows("test.jpg", "Printer")
            mock_win32.assert_called_once_with("test.jpg", "Printer")

    def test_missing_pywin32_raises_clear_error(self):
        """Нема pywin32 — зрозуміла помилка, а не тихий фолбек на Paint."""
        with patch.dict("sys.modules", {"win32print": None}):
            with pytest.raises(RuntimeError) as exc_info:
                _print_windows("test.jpg", "Printer")
            assert "pywin32" in str(exc_info.value)

    def test_win32print_error_raises_without_fallback(self):
        """win32print впав — помилка назовні, нічого додаткового не запускається."""
        with patch("core.printer._print_windows_win32", side_effect=RuntimeError("driver died")), \
                patch("win32print.EnumPrinters", return_value=self._printers("Printer")), \
                patch("subprocess.run") as mock_run:
            with pytest.raises(RuntimeError) as exc_info:
                _print_windows("test.jpg", "Printer")
            assert "driver died" in str(exc_info.value)
            mock_run.assert_not_called()

    def test_missing_printer_raises_with_available_list(self):
        """Принтера немає в системі — помилка зі списком доступних."""
        with patch("win32print.EnumPrinters",
                   return_value=self._printers("Microsoft Print to PDF", "HP LaserJet")):
            with pytest.raises(RuntimeError) as exc_info:
                _print_windows("test.jpg", "priPrinter")
            msg = str(exc_info.value)
            assert "priPrinter" in msg
            assert "Microsoft Print to PDF" in msg
            assert "HP LaserJet" in msg

    def test_printer_name_case_insensitive(self):
        """Порівняння імені принтера без урахування регістру."""
        with patch("core.printer._print_windows_win32") as mock_win32, \
                patch("win32print.EnumPrinters", return_value=self._printers("PRIprinter")):
            _print_windows("test.jpg", "priPrinter")
            mock_win32.assert_called_once()

    def test_no_printer_name_uses_shellexecute(self):
        """Якщо принтер не заданий — ShellExecute 'print'."""
        with patch("ctypes.windll.shell32.ShellExecuteW") as mock_shell:
            mock_shell.return_value = 42  # > 32 — успіх
            _print_windows("test.jpg", "")
            mock_shell.assert_called_once()

    def test_shellexecute_failure_raises(self):
        """Якщо ShellExecute повертає <= 32 — RuntimeError."""
        with patch("ctypes.windll.shell32.ShellExecuteW") as mock_shell:
            mock_shell.return_value = 0
            with pytest.raises(RuntimeError):
                _print_windows("test.jpg", "")

    def test_printer_name_set_no_shellexecute(self):
        """Якщо принтер заданий — ShellExecute не викликається."""
        with patch("core.printer._print_windows_win32"), \
                patch("win32print.EnumPrinters", return_value=self._printers("Printer")), \
                patch("ctypes.windll.shell32.ShellExecuteW") as mock_shell:
            _print_windows("test.jpg", "Printer")
            mock_shell.assert_not_called()


# ============================================================
# Тест 4: _print_unix
# ============================================================

class TestPrintUnix:
    """Перевірка друку на Linux/Mac."""

    def test_lp_command_with_printer(self):
        """lp з -d printer_name."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stderr="")
            _print_unix("test.jpg", "Printer")
            args = mock_run.call_args[0][0]
            assert args[0] == "lp"
            assert args[1] == "-d"
            assert args[2] == "Printer"
            assert args[3] == "test.jpg"

    def test_lp_command_without_printer(self):
        """lp без -d."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=0, stderr="")
            _print_unix("test.jpg", "")
            args = mock_run.call_args[0][0]
            assert args[0] == "lp"
            assert args[1] == "test.jpg"

    def test_lp_failure_raises(self):
        """lp повертає ненульовий код — RuntimeError."""
        with patch("subprocess.run") as mock_run:
            mock_run.return_value = MagicMock(returncode=1, stderr="printer error")
            with pytest.raises(RuntimeError) as exc_info:
                _print_unix("test.jpg", "Printer")
            assert "printer error" in str(exc_info.value)


# ============================================================
# Тест 5: print_image — інтеграційний
# ============================================================

class TestPrintImage:
    """Перевірка print_image з моками."""

    def test_windows_calls_print_windows(self):
        """На Windows викликається _print_windows."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        with patch("sys.platform", "win32"):
            with patch("core.printer._print_windows") as mock_print:
                with patch("core.printer._delayed_remove") as mock_remove:
                    print_image(img, "Printer")
                    mock_print.assert_called_once()
                    mock_remove.assert_called_once()

    def test_unix_calls_print_unix(self):
        """На Linux/Mac викликається _print_unix."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        with patch("sys.platform", "linux"):
            with patch("core.printer._print_unix") as mock_print:
                with patch("os.remove") as mock_remove:
                    print_image(img, "Printer")
                    mock_print.assert_called_once()
                    mock_remove.assert_called_once()

    def test_error_propagates(self):
        """Помилка друку проброшується назовні."""
        img = np.full((10, 10, 3), 128, dtype=np.uint8)
        with patch("sys.platform", "win32"):
            with patch("core.printer._print_windows", side_effect=RuntimeError("print failed")):
                with patch("core.printer._delayed_remove"):
                    with pytest.raises(RuntimeError) as exc_info:
                        print_image(img, "Printer")
                    assert "print failed" in str(exc_info.value)