"""
Тести шляху settings.ini: джерельний режим vs .exe (frozen).

У frozen-режимі налаштування мусять жити в %APPDATA% (тимчасовий каталог
розпакування onefile-exe втрачає зміни після перезапуску).
"""

import os
import sys

from config import app_settings


def test_source_mode_path_is_next_to_module():
    """Без заморожування — settings.ini поруч із config/app_settings.py."""
    path = app_settings._default_settings_path()
    expected = os.path.join(
        os.path.dirname(os.path.abspath(app_settings.__file__)), "settings.ini"
    )
    assert path == expected


def test_frozen_path_under_appdata(monkeypatch, tmp_path):
    """Frozen-режим — %APPDATA%/PhotoPrint/settings.ini + міграція вбудованих налаштувань."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))

    path = app_settings._default_settings_path()

    assert path == os.path.join(str(tmp_path), "PhotoPrint", "settings.ini")
    # у репо є вбудований config/settings.ini — він має скопіюватися
    assert os.path.exists(path)


def test_frozen_path_not_overwritten_on_repeat(monkeypatch, tmp_path):
    """Повторний виклик не перезаписує існуючий файл користувача."""
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setenv("APPDATA", str(tmp_path))

    folder = tmp_path / "PhotoPrint"
    folder.mkdir()
    own = folder / "settings.ini"
    own.write_text("[general]\nwindow_width = 777\n", encoding="utf-8")

    path = app_settings._default_settings_path()

    assert path == str(own)
    assert own.read_text(encoding="utf-8") == "[general]\nwindow_width = 777\n"
