"""
Тести для BatchProcessor.run_auto: віконна обробка з друком (батч 3 аудиту).

Перевіряють:
- друк іде суворо в порядку черги, навіть якщо обробка завершується не в порядку;
- пам'ять обмежена вікном (не всі образи тримаються до кінця фази друку);
- помилка обробки або друку не зупиняє решту черги;
- RAM-guard знижує кількість потоків при брак RAM (psutil).
"""

import os
import threading
import time
from types import SimpleNamespace

import pytest

from batch import batch_processor as bp_module
from batch.batch_processor import BatchProcessor


# ---------------------------------------------------------------------------
# Допоміжне
# ---------------------------------------------------------------------------

class _FakeImage:
    """Легкий заміник зображення з рахунком живих екземплярів."""

    live = 0
    max_live = 0

    def __init__(self, name: str = ""):
        self.name = name
        type(self).live += 1
        type(self).max_live = max(type(self).max_live, type(self).live)

    def copy(self):
        return _FakeImage(self.name)

    def __del__(self):
        type(self).live -= 1


@pytest.fixture(autouse=True)
def _reset_fake_image():
    _FakeImage.live = 0
    _FakeImage.max_live = 0
    yield


def _jpg_paths(*names: str) -> list[str]:
    """Псевдо-шляхи з .jpg (файли можуть не існувати, як в інших тестах)."""
    return [os.path.join("C:/test", f"{n}.jpg") for n in names]


def _patch_io(monkeypatch, delays: dict[str, float] | None = None,
              fail_load_on: set[str] | None = None,
              fail_print_on: set[str] | None = None):
    """
    Підміняє loader.load та друк. Повертає список імен надрукованих файлів
    (у порядку викликів друку).
    """
    delays = delays or {}
    fail_load_on = fail_load_on or set()
    fail_print_on = fail_print_on or set()
    printed: list[str] = []
    lock = threading.Lock()

    def fake_load(path):
        name = os.path.basename(path)
        if name in fail_load_on:
            raise IOError("тестова помилка читання")
        time.sleep(delays.get(name, 0.0))
        return _FakeImage(name)

    def fake_print(image, printer_name="", jpg_quality=95):
        if image.name in fail_print_on:
            raise RuntimeError("тестова помилка друку")
        with lock:
            printed.append(image.name)

    monkeypatch.setattr(bp_module.loader, "load", fake_load)
    monkeypatch.setattr(bp_module.printer_module, "print_image", fake_print)
    return printed


def _processor(paths: list[str], workers: int = 2) -> BatchProcessor:
    p = BatchProcessor({"autofix_enabled": False, "worker_threads": workers})
    p.set_files(paths)
    return p


# ---------------------------------------------------------------------------
# Порядок друку
# ---------------------------------------------------------------------------

def test_print_order_matches_queue_despite_out_of_order_processing(monkeypatch):
    """Обробка завершується у зворотному порядку — друк все одно в порядку черги."""
    names = ["a", "b", "c", "d", "e"]
    # перший файл обробиться найдовше, останній — найшвидше
    delays = {"a.jpg": 0.25, "b.jpg": 0.15, "c.jpg": 0.08, "d.jpg": 0.03, "e.jpg": 0.0}
    printed = _patch_io(monkeypatch, delays=delays)

    p = _processor(_jpg_paths(*names), workers=2)
    count = p.run_auto()

    assert count == 5
    assert printed == [f"{n}.jpg" for n in names]   # порядок друку = порядок черги
    assert p.current_index == 5


# ---------------------------------------------------------------------------
# Обмеження пам'яті вікном
# ---------------------------------------------------------------------------

def test_memory_bounded_by_window(monkeypatch):
    """
    20 файлів, 2 потоки → вікно 4. Одночасно живими не має бути всі 20 образів
    (стара реалізація тримала всі в results_map до фази друку).
    """
    names = [f"f{i:02d}" for i in range(20)]
    _patch_io(monkeypatch)

    p = _processor(_jpg_paths(*names), workers=2)
    count = p.run_auto()

    assert count == 20
    # верхня межа з запасом на GC/перетини: вікно(4) + потоки(2) + поточний
    assert _FakeImage.max_live <= 10
    assert _FakeImage.max_live < 20


# ---------------------------------------------------------------------------
# Стійкість до помилок
# ---------------------------------------------------------------------------

def test_processing_error_does_not_block_queue(monkeypatch):
    """Помилка читання одного файлу — on_error, решта друкується."""
    names = ["a", "b", "c", "d"]
    printed = _patch_io(monkeypatch, fail_load_on={"b.jpg"})
    errors: list[tuple[int, str, str]] = []

    p = _processor(_jpg_paths(*names), workers=2)
    count = p.run_auto(on_error=lambda i, f, m: errors.append((i, f, m)))

    assert count == 3
    assert printed == ["a.jpg", "c.jpg", "d.jpg"]
    assert len(errors) == 1
    idx, fname, msg = errors[0]
    assert (idx, fname) == (1, "b.jpg")
    assert "тестова помилка читання" in msg


def test_print_error_reported_and_others_printed(monkeypatch):
    """Помилка друку одного файлу — on_error, лічильник без нього, решта іде."""
    names = ["a", "b", "c"]
    printed = _patch_io(monkeypatch, fail_print_on={"b.jpg"})
    errors: list[tuple[int, str, str]] = []

    p = _processor(_jpg_paths(*names), workers=2)
    count = p.run_auto(on_error=lambda i, f, m: errors.append((i, f, m)))

    assert count == 2
    assert printed == ["a.jpg", "c.jpg"]
    assert [e[1] for e in errors] == ["b.jpg"]


# ---------------------------------------------------------------------------
# RAM guard (psutil)
# ---------------------------------------------------------------------------

def test_ram_guard_reduces_workers_when_memory_low(monkeypatch):
    """Мало доступної RAM — потоки знижуються (psutil реально працює)."""
    import psutil
    monkeypatch.setattr(
        psutil, "virtual_memory",
        lambda: SimpleNamespace(available=300 * 1024 * 1024),  # 300MB
    )
    p = BatchProcessor({})
    # 300MB * 0.6 / 150MB = 1.2 → 1 потік
    assert p._safe_worker_count(4) == 1


def test_ram_guard_keeps_workers_with_enough_memory(monkeypatch):
    """Достатньо RAM — кількість потоків не змінюється."""
    import psutil
    monkeypatch.setattr(
        psutil, "virtual_memory",
        lambda: SimpleNamespace(available=16 * 1024 * 1024 * 1024),  # 16GB
    )
    p = BatchProcessor({})
    assert p._safe_worker_count(4) == 4
