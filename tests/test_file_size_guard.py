"""
Тест-сторож розмірів файлів (AGENTS.md «Розмір файлів та архітектурні обмеження»).

Жорсткі межі для Python-модулів source-пакетів (core/, gui/, processing/,
batch/, config/, utils/):
- до 400 рядків включно — нову логіку можна додавати;
- понад 400 — технічний борг: файл має бути в tests/file_size_allowlist.txt,
  і його розмір не може рости (може тільки зменшуватися);
- після декомпозиції до ≤ 400 рядків запис треба прибрати зі списку боргу
  (список може тільки скорочуватися).

scaner/, tools/ та tests/ не перевіряються — це допоміжні засоби розробника
і тести, а не модулі програми.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIRS = ("core", "gui", "processing", "batch", "config", "utils")
MAX_LINES = 400
ALLOWLIST = Path(__file__).resolve().parent / "file_size_allowlist.txt"


def _load_allowlist() -> dict[str, int]:
    """Парсить список боргу: шлях -> записана кількість рядків."""
    result: dict[str, int] = {}
    if not ALLOWLIST.exists():
        return result
    for line in ALLOWLIST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        path, count = line.rsplit(":", 1)
        result[path.replace("\\", "/").strip()] = int(count)
    return result


def _count_lines(path: Path) -> int:
    with open(path, encoding="utf-8") as f:
        return sum(1 for _ in f)


def _all_source_files() -> list[Path]:
    files: list[Path] = []
    for d in SOURCE_DIRS:
        files.extend(sorted((ROOT / d).rglob("*.py")))
    return files


def test_files_over_limit_must_be_in_allowlist():
    """Файл > 400 рядків поза списком боргу — це порушення (треба декомпозиція)."""
    allow = _load_allowlist()
    offenders = []
    for f in _all_source_files():
        rel = f.relative_to(ROOT).as_posix()
        if rel in allow:
            continue
        lines = _count_lines(f)
        if lines > MAX_LINES:
            offenders.append(f"{rel} ({lines} рядків)")
    assert not offenders, (
        f"Файли понад {MAX_LINES} рядків, яких немає у списку боргу — "
        "декомпонуйте їх або свідомо додайте в tests/file_size_allowlist.txt:\n"
        + "\n".join(offenders)
    )


def test_allowlisted_files_do_not_grow():
    """Розмір файла зі списку боргу не може рости; записана кількість — стеля."""
    allow = _load_allowlist()
    grown = []
    for rel, recorded in sorted(allow.items()):
        f = ROOT / rel
        if not f.exists():
            continue  # файл видалено/перейменовано — окремий тест нижче
        lines = _count_lines(f)
        if lines > recorded:
            grown.append(f"{rel}: було {recorded}, стало {lines}")
    assert not grown, (
        "Розмір файлів зі списку боргу виріс — заборонено (AGENTS.md). "
        "Розбийте логіку на окремий модуль:\n" + "\n".join(grown)
    )


def test_allowlist_has_no_stale_entries():
    """
    Список боргу може тільки скорочуватися: запис мусить зникати, якщо файл
    декомпоновано (≤ 400 рядків) або видалено.
    """
    stale = []
    for rel in sorted(_load_allowlist()):
        f = ROOT / rel
        if not f.exists():
            stale.append(f"{rel} (файл не існує)")
        elif _count_lines(f) <= MAX_LINES:
            stale.append(f"{rel} ({_count_lines(f)} рядків ≤ {MAX_LINES})")
    assert not stale, (
        "Список боргу застарів — приберіть записи, які вже не потрібні:\n"
        + "\n".join(stale)
    )
