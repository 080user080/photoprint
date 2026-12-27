"""
Unit-тести для core/printer.py: основний шлях друку win32print і чіткі
помилки (mspaint-фолбек прибраний — сучасний Paint ігнорує /pt і не друкує).
"""

import os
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