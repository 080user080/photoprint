"""
Тести генератора мапи модулів MODULES.md (utils/modules_gen.py).
"""

import sys
from pathlib import Path

from utils import modules_gen


def _source_files():
    root = Path(modules_gen.__file__).resolve().parent.parent
    for pkg, _ in modules_gen.PACKAGE_SECTIONS:
        yield from modules_gen._package_files(root, pkg)


def test_no_placeholder_descriptions():
    """Жоден source-модуль не потрапляє в мапу із заглушкою — докстрінги обов'язкові."""
    placeholders = [p.name for p in _source_files()
                    if modules_gen._first_docstring_line(p) == modules_gen.PLACEHOLDER]
    assert placeholders == []


def test_build_content_deterministic():
    """Дві побудови підряд ідентичні; мапа містить сама себе і відомі модулі."""
    first = modules_gen.build_content()
    second = modules_gen.build_content()
    assert first == second
    assert "modules_gen.py" in first
    assert "main_window.py" in first
    assert "## core/" in first
    assert "## tests/" in first


def test_refresh_writes_only_on_difference(tmp_path):
    """Refresh пише MODULES.md лише коли вміст відрізняється від поточного."""
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "demo.py").write_text('"""Демо-модуль."""\n', encoding="utf-8")
    out = tmp_path / "MODULES.md"

    assert modules_gen.refresh_modules_map(root=tmp_path, output=out) is True
    content = out.read_text(encoding="utf-8")
    assert "`demo.py` — Демо-модуль." in content

    # того самого вмісту — повторний запис не відбувається
    assert modules_gen.refresh_modules_map(root=tmp_path, output=out) is False


def test_refresh_skipped_when_frozen(monkeypatch, tmp_path):
    """У .exe (frozen) генератор нічого не пише — дерева джерел там немає."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    out = tmp_path / "MODULES.md"
    assert modules_gen.refresh_modules_map(root=tmp_path, output=out) is False
    assert not out.exists()


def test_broken_module_does_not_crash_generator(tmp_path):
    """Пошкоджений синтаксис модуля — заглушка в мапі, а не падіння генератора."""
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "broken.py").write_text("def (: invalid", encoding="utf-8")
    out = tmp_path / "MODULES.md"

    assert modules_gen.refresh_modules_map(root=tmp_path, output=out) is True
    assert modules_gen.PLACEHOLDER in out.read_text(encoding="utf-8")
