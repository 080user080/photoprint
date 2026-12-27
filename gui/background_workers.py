"""
Фонові воркери головного вікна: авто-режим, одна операція, резервна детекція кадрування.
"""

from PyQt6.QtCore import QObject, pyqtSignal

from batch.batch_processor import BatchProcessor


# ---------------------------------------------------------------------------
# Worker для авто-режиму (окремий потік — GUI не зависає)
# ---------------------------------------------------------------------------

class AutoWorker(QObject):
    progress = pyqtSignal(int, int, str)        # (1-based index, total, filename) — фаза 1 (обробка)
    print_progress = pyqtSignal(int, int, str) # (1-based index, total, filename) — фаза 2 (друк)
    error    = pyqtSignal(int, str, str)        # (index, filename, message)
    finished = pyqtSignal(int)                  # кількість надрукованих

    def __init__(self, processor: BatchProcessor):
        super().__init__()
        self._p = processor

    def run(self):
        count = self._p.run_auto(
            on_progress=lambda c, t, f: self.progress.emit(c, t, f),
            on_print_progress=lambda c, t, f: self.print_progress.emit(c, t, f),
            on_error=lambda i, f, m: self.error.emit(i, f, m),
        )
        self.finished.emit(count)


# ---------------------------------------------------------------------------
# Worker для однієї операції обробки (фоновий потік)
# ---------------------------------------------------------------------------

class SingleImageWorker(QObject):
    """
    Виконує одну операцію обробки зображення у фоновому потоці.
    func: callable() -> np.ndarray  (або tuple)
    """
    finished = pyqtSignal(object)   # результат операції (np.ndarray або tuple)
    error    = pyqtSignal(str)      # повідомлення про помилку

    def __init__(self, func):
        super().__init__()
        self._func = func

    def run(self):
        try:
            result = self._func()
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))


class CropDetectWorker(QObject):
    """
    TODO2 крок 3.2: легка фонова детекція кутів кадрування.
    На відміну від SingleImageWorker — НЕ блокує кнопки і НЕ показує прогрес-бар.
    func: callable() -> np.ndarray | None
    """
    finished = pyqtSignal(object)   # результат (np.ndarray | None)
    error    = pyqtSignal(str)

    def __init__(self, func):
        super().__init__()
        self._func = func

    def run(self):
        try:
            result = self._func()
            self.finished.emit(result)
        except Exception as e:
            self.error.emit(str(e))
