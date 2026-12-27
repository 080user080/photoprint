"""
Генерація мапи модулів MODULES.md з коду.

Мапа будується автоматично: обхід source-пакетів, перший рядок докстрінга
кожного модуля, боргові мітки з tests/file_size_allowlist.txt. Оновлюється
на старті тестів (tests/conftest.py) та при запуску програми (main.py).
У .exe (frozen) — пропускається: там немає дерева джерел.
"""

import ast
import os
import sys
import tempfile
from pathlib import Path

from utils.logger import get_logger

logger = get_logger(__name__)

# Межі з AGENTS.md — для боргових міток у мапі
DEBT_LIMIT = 400
DECOMPOSE_LIMIT = 600

# Порядок секцій пакетів: (ім'я пакета, підзаголовок)
PACKAGE_SECTIONS = (
    ("core", "ввід/вивід файлів"),
    ("processing", "обробка зображень (без Qt-залежностей)"),
    ("gui", "інтерфейс (PyQt6)"),
    ("batch", "пакетна обробка"),
    ("config", "налаштування"),
    ("utils", "утиліти"),
    ("scaner", "автономна утиліта розробника (поза основною програмою)"),
)

PLACEHOLDER = "(немає опису — додайте докстрінг модулю)"


def _first_docstring_line(path: Path) -> str:
    """Перший рядок докстрінга модуля; заглушка, якщо докстрінга немає."""
    try:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        doc = ast.get_docstring(tree)
        if doc:
            first = doc.strip().splitlines()[0].strip()
            if first:
                return first
    except (SyntaxError, OSError, ValueError):
        pass
    return PLACEHOLDER


def _package_files(root: Path, pkg: str) -> list[Path]:
    """*.py пакета (без __init__.py та __pycache__), відсортовані для детермінізму."""
    pkg_dir = root / pkg
    if not pkg_dir.is_dir():
        return []
    return sorted(
        p for p in pkg_dir.rglob("*.py")
        if p.name != "__init__.py" and "__pycache__" not in p.parts
    )


def _load_debt(root: Path) -> list[tuple[str, int]]:
    """Список боргу з tests/file_size_allowlist.txt: [(шлях, рядки)]."""
    allowlist = root / "tests" / "file_size_allowlist.txt"
    items: list[tuple[str, int]] = []
    if not allowlist.exists():
        return items
    for line in allowlist.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        try:
            rel, count = line.rsplit(":", 1)
            items.append((rel.strip(), int(count)))
        except ValueError:
            continue
    return items


def build_content(root: Path | None = None) -> str:
    """Будує повний вміст MODULES.md. Детермінований: той самий код → той самий текст."""
    root = root or Path(__file__).resolve().parent.parent
    lines: list[str] = []

    lines.append("# MODULES — мапа модулів проєкту")
    lines.append("")
    lines.append("Файл генерується автоматично (utils/modules_gen.py) — НЕ редаґуйте вручну.")
    lines.append("Оновлюється на старті тестів та при запуску програми. Описи модуля — це перший")
    lines.append("рядок його докстрінга; борг — tests/file_size_allowlist.txt.")
    lines.append("")
    lines.append("Перед аналізом коду читай цей файл (AGENTS.md §0.2). Нова функція потрапляє в модуль,")
    lines.append("який відповідає за її область; якщо відповідного модуля немає — створи новий")
    lines.append("(AGENTS.md §4.1), а не нагромаджуй логіку в найбільшому файлі.")
    lines.append("")

    # main.py
    main_py = root / "main.py"
    lines.append("## main.py")
    if main_py.exists():
        lines.append(_first_docstring_line(main_py))
    else:
        lines.append(PLACEHOLDER)
    lines.append("")

    # Пакети
    for pkg, subtitle in PACKAGE_SECTIONS:
        lines.append(f"## {pkg}/ — {subtitle}")
        for f in _package_files(root, pkg):
            rel = f.relative_to(root / pkg).as_posix()
            lines.append(f"- `{rel}` — {_first_docstring_line(f)}")
        lines.append("")

    # old/ — архів
    lines.append("## old/ — архів legacy-коду (не імпортується основною програмою)")
    old_dir = root / "old"
    if old_dir.is_dir():
        for f in sorted(
            p for p in old_dir.rglob("*.py")
            if p.name != "__init__.py" and "__pycache__" not in p.parts
        ):
            rel = f.relative_to(old_dir).as_posix()
            lines.append(f"- `{rel}` — {_first_docstring_line(f)}")
    lines.append("")

    # models/
    lines.append("## models/")
    models_dir = root / "models"
    onnx_files = sorted(models_dir.glob("*.onnx")) if models_dir.is_dir() else []
    if onnx_files:
        for f in onnx_files:
            size_kb = max(1, f.stat().st_size // 1024)
            lines.append(f"- `{f.name}` (~{size_kb} КБ) — ONNX-модель, скоммічена у репо "
                         "(програма працює офлайн).")
    else:
        lines.append("(моделей немає)")
    lines.append("")

    # tests/ — статична секція (індивідуальні тести в мапі не перелічуються)
    lines.append("## tests/")
    lines.append("- `unit/` — unit-тести (pytest; CI запускає на Windows).")
    lines.append("- `scenarios/` + `gui_tester.py` — GUI-сценарії, потребують реального desktop (маркер gui).")
    lines.append("- `test_images/` — тестові зображення для сценаріїв (беруться як glob *.jpg).")
    lines.append("- `conftest.py` — корінь проєкту в sys.path, загальні фікстури, оновлення MODULES.md.")
    lines.append("- `test_file_size_guard.py` + `file_size_allowlist.txt` — сторож розмірів файлів.")
    lines.append("")

    # Статичні правила
    lines.append("## Куди додавати нову функціональність")
    lines.append("- Новий етап обробки → окремий модуль у processing/ + мінімальна інтеграція через pipeline.py.")
    lines.append("- Новий елемент GUI → модуль gui/ за відповідальністю.")
    lines.append("- Нове налаштування → config/app_settings.py + вікно settings_window.py.")
    lines.append("- Спільна допоміжна логіка → utils/, якщо вона справді перевикористовується.")
    lines.append("")

    lines.append("## Межі розміру файлів (AGENTS.md)")
    lines.append(f"До {DEBT_LIMIT} рядків — нову логіку можна додавати; понад {DEBT_LIMIT} — нову функціональність")
    lines.append(f"заборонено; понад {DECOMPOSE_LIMIT} — спершу декомпозиція окремим комітом.")
    debt = sorted(_load_debt(root), key=lambda item: -item[1])
    if debt:
        lines.append("Технічний борг (tests/file_size_allowlist.txt), за спаданням розміру:")
        for rel, count in debt:
            marker = " — потрібна декомпозиція" if count > DECOMPOSE_LIMIT else ""
            lines.append(f"- `{rel}` — {count} рядків{marker}")
    else:
        lines.append("Технічний борг: відсутній.")
    lines.append("")

    return "\n".join(lines)


def refresh_modules_map(root: Path | None = None, output: Path | None = None) -> bool:
    """
    Оновлює MODULES.md, якщо вміст відрізняється від поточного.

    Повертає True, якщо файл було переписано. У frozen-режимі (.exe) —
    пропускає. Будь-яка помилка лишається в лозі й не кидається назовні:
    документація не має валити ні програму, ні тести.
    """
    if getattr(sys, "frozen", False):
        return False
    try:
        root = Path(root) if root is not None else Path(__file__).resolve().parent.parent
        output = Path(output) if output is not None else root / "MODULES.md"
        content = build_content(root)

        current = None
        if output.exists():
            current = output.read_text(encoding="utf-8")
        # порівняння з нормалізацією CRLF: на машинах з autocrlf=true файл може
        # лежати з CRLF — вміст той самий, переписувати його непотрібно
        if current is not None and current.replace("\r\n", "\n") == content:
            return False

        # Атомарний запис: тимчасовий файл у тій самій папці + replace (конвенція репо)
        folder = output.parent
        folder.mkdir(parents=True, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=str(folder), prefix=".modules_", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
                f.write(content)
            os.replace(tmp_path, output)
        except BaseException:
            try:
                os.remove(tmp_path)
            except OSError:
                pass
            raise
        logger.info("MODULES.md оновлено генератором")
        return True
    except Exception as exc:
        logger.warning(f"modules_gen: не вдалося оновити MODULES.md: {exc}", exc_info=True)
        return False
