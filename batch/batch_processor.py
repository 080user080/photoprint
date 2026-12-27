"""
Пакетна обробка зображень: паралельна обробка вікном + друк у порядку черги.
Не залежить від GUI модулів.
GUI не звертається до _index напряму — тільки через публічний API.
"""

import os
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor, Future
from typing import Callable
import numpy as np

from core import loader, saver, printer as printer_module
from processing import pipeline
from utils import file_utils
from utils.logger import get_logger

# Константи для налаштувань за замовчуванням
DEFAULT_SHARPEN_STRENGTH = 0.4
DEFAULT_HDR_STRENGTH = 0.5
DEFAULT_JPG_QUALITY = 95
DEFAULT_CLASSIFY_BW_STD_THRESH = 20.0
DEFAULT_CLASSIFY_EDGE_RATIO_MIN = 0.03
DEFAULT_CLASSIFY_LINE_COUNT_MIN = 3
DEFAULT_SHADOW_HIGHLIGHT_STRENGTH = 0.0

# Константи для паралельної обробки
DEFAULT_WORKER_THREADS = 4   # fallback якщо не передано через settings
PRINT_LOCK_TIMEOUT = 30.0    # секунд максимум чекати на принтер

# Обмеження RAM: не більше ніж MAX_RAM_RATIO від доступної
RAM_GUARD_ENABLED = True
MAX_RAM_RATIO = 0.6   # використовуємо максимум 60% RAM
BYTES_PER_WORKER_ESTIMATE = 150 * 1024 * 1024  # 150MB на потік (вхід + вихід + pipeline)


class BatchProcessor:

    def __init__(self, settings: dict):
        self._logger = get_logger(__name__)
        self.settings = settings
        self._files: list[str] = []
        self._index: int = 0

    # ------------------------------------------------------------------
    # Черга
    # ------------------------------------------------------------------

    def set_files(self, paths: list[str]) -> None:
        self._files = file_utils.filter_supported(paths)
        self._index = 0

    def add_files(self, paths: list[str]) -> None:
        new = file_utils.filter_supported(paths)
        # Уникаємо дублікатів
        existing = set(self._files)
        for p in new:
            if p not in existing:
                self._files.append(p)
                existing.add(p)

    def sync_new_files(self, paths: list[str]) -> None:
        """
        Синхронізує чергу процесора з новими файлами GUI-черги (TODO 2.5-b).

        Відмінність від set_files: НЕ скидає _index, а лише додає нові шляхи.
        Використовується, коли процесор уже має частково пройдену чергу,
        а користувач додав нові файли в GUI-чергу — щоб не "губити" позицію
        друку і не друкувати вже оброблені файли повторно.

        Якщо процесор порожній — еквівалентний set_files (додає всі шляхи).
        """
        self.add_files(paths)

    def add_folder(self, folder: str) -> None:
        self.add_files(file_utils.collect_images_from_folder(folder))

    def clear(self) -> None:
        self._files = []
        self._index = 0

    @property
    def files(self) -> list[str]:
        return list(self._files)

    @property
    def total(self) -> int:
        return len(self._files)

    @property
    def current_index(self) -> int:
        """Поточна позиція у черзі (публічний, read-only)."""
        return self._index

    # ------------------------------------------------------------------
    # Memory guard
    # ------------------------------------------------------------------

    def _safe_worker_count(self, requested: int) -> int:
        """
        Зменшує кількість потоків якщо доступної RAM недостатньо.
        Якщо psutil не встановлено — повертає requested без змін.
        """
        if not RAM_GUARD_ENABLED:
            return requested
        try:
            import psutil
            available = psutil.virtual_memory().available
            max_by_ram = max(1, int(available * MAX_RAM_RATIO / BYTES_PER_WORKER_ESTIMATE))
            safe = min(requested, max_by_ram)
            if safe < requested:
                self._logger.info(
                    f"RAM guard: знижено потоки {requested}→{safe} "
                    f"(доступно {available // 1024 // 1024}MB)"
                )
            return safe
        except ImportError:
            return requested

    # ------------------------------------------------------------------
    # Авто-режим
    # ------------------------------------------------------------------

    def run_auto(
        self,
        on_progress: Callable[[int, int, str], None] | None = None,
        on_error:    Callable[[int, str, str], None] | None = None,
        on_print_progress: Callable[[int, int, str], None] | None = None,
    ) -> int:
        """
        Паралельна обробка файлів через ThreadPoolExecutor.
        Фаза 1: завантаження + pipeline — паралельно (N потоків).
        Фаза 2: друк — послідовно в порядку черги (щоб зберегти порядок).

        on_progress(current_1based, total, filename)     — для фази 1 (обробка)
        on_print_progress(current_1based, total, filename) — для фази 2 (друк)
        on_error(index, filename, message)
        Повертає кількість успішно надрукованих.

        Обробка та друк чергуються через вікно: в пам'яті одночасно тримається
        не більше window_limit образів, друк іде суворо в порядку черги.
        Друк стартує, щойно готовий найстаріший файл, не чекаючи всі чергу.
        """
        s = self.settings
        n_workers = self._safe_worker_count(
            s.get("worker_threads", DEFAULT_WORKER_THREADS)
        )
        printed = 0
        total = self.total

        # Лічильник для thread-safe прогресу
        progress_lock = threading.Lock()
        progress_counter = [0]   # список щоб мутабельний у closure

        def _process_one(idx: int, path: str):
            """
            Виконується у потоці ThreadPoolExecutor.
            Повертає (idx, path, processed_image) або кидає виняток.
            НЕ виконує друк — він залишається у головному потоці.
            """
            filename = os.path.basename(path)
            image = None
            processed = None
            try:
                image = loader.load(path)
                if s.get("autofix_enabled", True):
                    processed, _, _ = pipeline.run_autofix(
                        image,
                        sharpen_strength=s.get("sharpen_strength", DEFAULT_SHARPEN_STRENGTH),
                        hdr_strength=s.get("hdr_strength", DEFAULT_HDR_STRENGTH),
                        use_hdr=s.get("hdr_in_autofix", True),
                        use_perspective=s.get("auto_perspective", False),
                        bw_binary=s.get("bw_binary", False),
                        classify_bw_std_thresh=s.get("classify_bw_std_thresh", DEFAULT_CLASSIFY_BW_STD_THRESH),
                        classify_edge_ratio_min=s.get("classify_edge_ratio_min", DEFAULT_CLASSIFY_EDGE_RATIO_MIN),
                        classify_line_count_min=s.get("classify_line_count_min", DEFAULT_CLASSIFY_LINE_COUNT_MIN),
                        shadow_highlight_strength=s.get("shadow_highlight_strength", DEFAULT_SHADOW_HIGHLIGHT_STRENGTH),
                        autofix_contrast=s.get("autofix_contrast", 0.15),
                        settings=s,
                    )
                else:
                    processed = image.copy()

                # Зберігаємо якщо потрібно
                self._maybe_save(processed, path)

                # Thread-safe оновлення прогресу
                with progress_lock:
                    progress_counter[0] += 1
                    cur = progress_counter[0]
                if on_progress:
                    on_progress(cur, total, filename)

                return idx, path, processed

            finally:
                # Явне звільнення пам'яті після обробки
                if image is not None:
                    del image
                # processed НЕ видаляємо — він потрібен для друку

        # Обробка і друк чергуються через вікно: в пам'яті одночасно не більше
        # window_limit образів; друк суворо в порядку черги (беремо найстаріше
        # завдання). Інакше велика черга тримала б усі оброблені образи до
        # кінця фази друку і з'їдала б усю RAM.
        window_limit = n_workers + 2
        pending: deque[tuple[int, Future]] = deque()

        with ThreadPoolExecutor(max_workers=n_workers) as executor:
            next_idx = 0
            while pending or next_idx < total:
                # Наповнюємо вікно новими завданнями в порядку черги
                while next_idx < total and len(pending) < window_limit:
                    path = self._files[next_idx]
                    pending.append((next_idx, executor.submit(_process_one, next_idx, path)))
                    next_idx += 1

                # Беремо найстаріше завдання — це гарантує порядок друку
                idx, future = pending.popleft()
                path = self._files[idx]
                filename = os.path.basename(path)

                try:
                    _, _, processed = future.result()
                except Exception as exc:
                    self._logger.error(
                        f"Помилка обробки файлу {filename}: {exc}", exc_info=True
                    )
                    if on_error:
                        on_error(idx, filename, str(exc))
                    continue

                # Завдання 2.4: прогрес друку
                if on_print_progress:
                    on_print_progress(idx + 1, total, filename)

                try:
                    printer_module.print_image(
                        processed,
                        printer_name=s.get("printer_name", ""),
                        jpg_quality=s.get("jpg_quality", DEFAULT_JPG_QUALITY),
                    )
                    printed += 1
                except Exception as exc:
                    self._logger.error(
                        f"Помилка друку файлу {filename}: {exc}", exc_info=True
                    )
                    if on_error:
                        on_error(idx, filename, str(exc))
                finally:
                    del processed   # звільняємо пам'ять до наступного файлу

        self._index = total
        return printed

    # ------------------------------------------------------------------
    # Ручний режим
    # ------------------------------------------------------------------

    def has_next(self) -> bool:
        return self._index < self.total

    def current_file(self) -> str | None:
        if self._index < self.total:
            return self._files[self._index]
        return None

    def load_current(self) -> np.ndarray:
        path = self.current_file()
        if path is None:
            raise RuntimeError("Черга порожня")
        return loader.load(path)

    def print_current(self, processed_image: np.ndarray) -> str:
        """
        Друкує зображення, зберігає якщо потрібно, переходить до наступного.
        Повертає шлях надрукованого файлу.
        """
        path = self.current_file()
        if path is None:
            raise RuntimeError("Немає поточного файлу")
        s = self.settings
        self._maybe_save(processed_image, path)
        printer_module.print_image(
            processed_image,
            printer_name=s.get("printer_name", ""),
            jpg_quality=s.get("jpg_quality", DEFAULT_JPG_QUALITY),
        )
        self._index += 1
        return path

    def skip_current(self) -> str | None:
        """Пропускає поточний файл. Повертає пропущений шлях."""
        path = self.current_file()
        self._index += 1
        return path

    # ------------------------------------------------------------------
    # Внутрішнє
    # ------------------------------------------------------------------

    def _maybe_save(self, image: np.ndarray, source_path: str) -> None:
        folder = self.settings.get("save_folder", "")
        if not folder:
            return
        # Додаємо суфікс _edited щоб не перезаписувати оригінал
        out_path = file_utils.build_output_path(source_path, folder, suffix="_edited")
        saver.save(image, out_path, quality=self.settings.get("jpg_quality", DEFAULT_JPG_QUALITY))