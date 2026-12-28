"""
Тести рецептів «шість квадратів»: рецепти з параметрів налаштувань,
з нескладених параметрів і без налаштувань взагалі.
"""

import numpy as np

from processing import six_grid_recipes


def _image() -> np.ndarray:
    """Темний прямокутник на середньому фоні — є тіні для висвітлення."""
    img = np.full((60, 80, 3), 160, dtype=np.uint8)
    img[15:45, 20:60] = 40
    return img


def test_all_variants_return_same_shape():
    img = _image()
    for key in six_grid_recipes.VARIANT_KEYS:
        out = six_grid_recipes.build_variant(key, img)
        assert out.shape == img.shape, key
        assert out.dtype == np.uint8, key


def test_sharpen_changes_blurred_image():
    img = _image()
    out = six_grid_recipes.build_variant("sharpen", img)
    assert not np.array_equal(out, img)


def test_contrast_variant_uses_percentiles():
    img = _image()
    tight = six_grid_recipes.build_variant(
        "contrast", img, {"six_grid_contrast_low": 40.0, "six_grid_contrast_high": 60.0}
    )
    wide = six_grid_recipes.build_variant("contrast", img)
    assert not np.array_equal(tight, wide)


def test_blur_variant_highlight_step_changes_image():
    """Висвітлення тіней реагує на силу; далі відсотковий контраст може
    нівелювати різницю — тому перевіряємо саме перший крок рецепта."""
    from processing import shadow_highlight

    img = _image()
    zero = shadow_highlight.apply_shadow_highlight(img, 0.0)
    strong = shadow_highlight.apply_shadow_highlight(img, 2.0)
    assert not np.array_equal(zero, strong)
    # Повний рецепт «для мутного» повертає зображення того самого розміру
    out = six_grid_recipes.build_variant(
        "blur", img, {"six_grid_blur_highlight_strength": 2.0}
    )
    assert out.shape == img.shape


def test_settings_none_uses_defaults():
    """Без налаштувань рецепти працюють на типових значеннях."""
    img = _image()
    out = six_grid_recipes.build_variant("contrast_sharpen", img, None)
    assert out.shape == img.shape


def test_autofix_variant_runs():
    img = _image()
    out = six_grid_recipes.build_variant(
        "autofix", img, {"six_grid_autofix_contrast": 0.3, "hdr_in_autofix": False}
    )
    assert out.shape == img.shape


def test_variant_keys_match_functions():
    assert set(six_grid_recipes.VARIANT_KEYS) == set(six_grid_recipes.RECIPE_FUNCTIONS)


def test_sharpen_ignores_other_squares_keys():
    """Квадрат 3 читає лише свою силу: ключі квадратів 5–6 на нього не впливають."""
    img = _image()
    base = six_grid_recipes.build_variant("sharpen", img, {"six_grid_sharpen_strength": 0.7})
    other = six_grid_recipes.build_variant("sharpen", img, {
        "six_grid_sharpen_strength": 0.7,
        "six_grid_contrast_sharpen_strength": 2.0,
        "six_grid_autofix_sharpen_strength": 2.0,
    })
    assert np.array_equal(base, other)


def test_contrast_ignores_contrast_sharpen_percents():
    """Квадрат 2 не залежить від власних відсотків квадрата 5."""
    img = _image()
    shared = {"six_grid_contrast_low": 10.0, "six_grid_contrast_high": 90.0}
    base = six_grid_recipes.build_variant("contrast", img, shared)
    other = six_grid_recipes.build_variant("contrast", img, {
        **shared,
        "six_grid_contrast_sharpen_low": 40.0,
        "six_grid_contrast_sharpen_high": 60.0,
        "six_grid_contrast_sharpen_strength": 2.0,
    })
    assert np.array_equal(base, other)


def test_contrast_sharpen_uses_own_keys_only():
    """Квадрат 5: власні відсотки й ожилий ключ сили; спільні ключі ігноруються."""
    img = _image()
    own = {
        "six_grid_contrast_sharpen_low": 10.0,
        "six_grid_contrast_sharpen_high": 90.0,
        "six_grid_contrast_sharpen_strength": 0.8,
    }
    base = six_grid_recipes.build_variant("contrast_sharpen", img, own)
    with_shared_changed = six_grid_recipes.build_variant("contrast_sharpen", img, {
        **own,
        "six_grid_contrast_low": 45.0,
        "six_grid_contrast_high": 55.0,
        "six_grid_sharpen_strength": 2.0,
    })
    assert np.array_equal(base, with_shared_changed)
    own_percents_changed = six_grid_recipes.build_variant("contrast_sharpen", img, {
        **own, "six_grid_contrast_sharpen_low": 45.0, "six_grid_contrast_sharpen_high": 55.0,
    })
    assert not np.array_equal(base, own_percents_changed)
    # Сила різкості на плоскому малюнку не видно — беремо шумне зображення.
    rng = np.random.default_rng(1)
    noisy = np.clip(img.astype(np.int16) + rng.integers(-25, 26, img.shape), 0, 255).astype(np.uint8)
    wide = {"six_grid_contrast_sharpen_low": 0.0, "six_grid_contrast_sharpen_high": 100.0}
    sharpened = six_grid_recipes.build_variant("contrast_sharpen", noisy, {
        **wide, "six_grid_contrast_sharpen_strength": 1.5,
    })
    unsharpened = six_grid_recipes.build_variant("contrast_sharpen", noisy, {
        **wide, "six_grid_contrast_sharpen_strength": 0.0,
    })
    assert not np.array_equal(sharpened, unsharpened)


def test_autofix_uses_own_sharpen_strength(monkeypatch):
    """Квадрат 6 бере силу різкості зі свого ключа, а не зі спільного квадрата 3."""
    seen = {}

    def _fake_run_autofix(image, **kwargs):
        seen.update(kwargs)
        return image.copy(), "ok", []

    monkeypatch.setattr(six_grid_recipes.pipeline, "run_autofix", _fake_run_autofix)
    six_grid_recipes.build_variant("autofix", _image(), {
        "six_grid_sharpen_strength": 9.9,
        "six_grid_autofix_sharpen_strength": 0.77,
    })
    assert seen["sharpen_strength"] == 0.77


def test_autofix_passes_classify_settings_and_forced_type(monkeypatch):
    """Автофікс сітки бере пороги класифікації та bw_binary із загальних
    налаштувань програми, а навʼязаний тип — із внутрішнього ключа сесії."""
    seen = {}

    def _fake_run_autofix(image, **kwargs):
        seen.update(kwargs)
        return image.copy(), "ok", []

    monkeypatch.setattr(six_grid_recipes.pipeline, "run_autofix", _fake_run_autofix)
    six_grid_recipes.build_variant("autofix", _image(), {
        "classify_bw_std_thresh": 33.0,
        "classify_edge_ratio_min": 0.07,
        "classify_line_count_min": 9,
        "bw_binary": True,
        "six_grid_forced_doc_type": "bw_document",
    })
    assert seen["classify_bw_std_thresh"] == 33.0
    assert seen["classify_edge_ratio_min"] == 0.07
    assert seen["classify_line_count_min"] == 9
    assert seen["bw_binary"] is True
    assert seen["doc_type"] == "bw_document"


def test_classify_doc_type_uses_settings_thresholds(monkeypatch):
    seen = {}

    def _fake_classify(image, bw_std_thresh, edge_ratio_min, line_count_min):
        seen.update(bw_std_thresh=bw_std_thresh, edge_ratio_min=edge_ratio_min,
                    line_count_min=line_count_min)
        return "photo"

    monkeypatch.setattr(six_grid_recipes.doc_classifier, "classify", _fake_classify)
    out = six_grid_recipes.classify_doc_type(
        np.zeros((2, 2, 3), dtype=np.uint8),
        {"classify_bw_std_thresh": 11.0, "classify_edge_ratio_min": 0.05,
         "classify_line_count_min": 7},
    )
    assert out == "photo"
    assert seen == {"bw_std_thresh": 11.0, "edge_ratio_min": 0.05, "line_count_min": 7}


def test_unknown_key_raises():
    img = _image()
    try:
        six_grid_recipes.build_variant("nope", img)
        assert False, "мала б бути помилка"
    except KeyError:
        pass
