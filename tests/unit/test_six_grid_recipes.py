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


def test_unknown_key_raises():
    img = _image()
    try:
        six_grid_recipes.build_variant("nope", img)
        assert False, "мала б бути помилка"
    except KeyError:
        pass
