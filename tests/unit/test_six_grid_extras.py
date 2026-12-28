"""
Тести extras сітки «шість квадратів»: парсинг/формат рядка налаштувань,
клампінг, ігнорування битого вводу, злиття з живими повзунками програми.
"""

import pytest

from processing import six_grid_extras as ex


def test_empty_and_none_give_no_extras():
    assert ex.parse_extras("") == {}
    assert ex.parse_extras(None) == {}
    assert ex.parse_extras("   ") == {}


def test_parse_known_names_values():
    out = ex.parse_extras("brightness=0.3;sharpen_strength=0.8;grayscale=1")
    assert out == {"brightness": 0.3, "sharpen_strength": 0.8, "grayscale": True}


def test_unknown_names_and_garbage_ignored():
    out = ex.parse_extras("nope=1;brightness;brightness=abc;=0.5;;hdr_strength=0.2")
    assert out == {"hdr_strength": 0.2}


def test_grayscale_off_spellings_mean_absent():
    assert ex.parse_extras("grayscale=0") == {}
    assert ex.parse_extras("grayscale=false") == {}


def test_values_clamped_to_panel_ranges():
    out = ex.parse_extras("brightness=5;shadow_highlight=-3;sharpen_strength=2")
    assert out == {"brightness": 1.0, "shadow_highlight": 0.0, "sharpen_strength": 1.0}


def test_format_parse_roundtrip():
    values = {"brightness": 0.25, "contrast": -0.5, "grayscale": True}
    assert ex.parse_extras(ex.format_extras(values)) == values
    assert ex.format_extras({}) == ""


def test_format_skips_false_grayscale():
    assert ex.format_extras({"grayscale": False, "hdr_strength": 0.5}) == "hdr_strength=0.5"


def test_non_string_input_ignored():
    assert ex.parse_extras(123) == {}
    assert ex.parse_extras({"brightness": 0.5}) == {}


def test_extras_for_variant_reads_own_key_only():
    settings = {
        "six_grid_sharpen_extras": "brightness=0.4",
        "six_grid_blur_extras": "grayscale=1",
    }
    assert ex.extras_for_variant(settings, "sharpen") == {"brightness": 0.4}
    assert ex.extras_for_variant(settings, "blur") == {"grayscale": True}
    assert ex.extras_for_variant(settings, "contrast") == {}
    assert ex.extras_for_variant(None, "sharpen") == {}


def test_effective_values_extras_override_live_sliders():
    base = {"brightness": 0.1, "contrast": 0.2, "grayscale": False, "sharpen_strength": 0.0}
    settings = {"six_grid_sharpen_extras": "brightness=0.9;grayscale=1"}
    out = ex.effective_values(settings, "sharpen", base)
    assert out["brightness"] == pytest.approx(0.9)     # extras переміг живий повзунок
    assert out["grayscale"] is True
    assert out["contrast"] == 0.2                      # решта лишається живою
    assert base["brightness"] == 0.1                   # base не змінено


def test_effective_values_without_extras_is_copy_of_base():
    base = {"brightness": 0.1, "grayscale": True}
    out = ex.effective_values({}, "blur", base)
    assert out == base
    assert out is not base
