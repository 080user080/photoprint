"""
Рецепти п'яти варіантів обробки для режиму перегляду «шість квадратів».

Кожен рецепт — чиста функція (image, settings) -> np.ndarray; параметри
беруться з налаштувань секції [six_grid], жодного жорсткого зашивання.
Порядок варіантів відповідає сітці 2×3 (див. gui/six_grid.py).
"""

import numpy as np

from processing import doc_classifier, pipeline, shadow_highlight

# Ключі варіантів у порядку сітки:
# лівий стовпець зверху вниз: різкість, контраст+різкість;
# правий стовпець зверху вниз: контраст, для мутного, автофікс.
VARIANT_KEYS = (
    "sharpen",
    "contrast_sharpen",
    "contrast",
    "blur",
    "autofix",
)


def _get(settings, key, default):
    """Значення налаштування з fallback (settings може бути None)."""
    if settings:
        return settings.get(key, default)
    return default


def apply_sharpen(image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Різкість із параметром six_grid_sharpen_strength."""
    strength = _get(settings, "six_grid_sharpen_strength", 0.4)
    return pipeline.run_sharpen(image, strength=strength)


def apply_contrast(image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Авто-контраст із відсотками six_grid_contrast_low/high."""
    return pipeline.run_auto_contrast(
        image,
        percentile_low=_get(settings, "six_grid_contrast_low", 5.0),
        percentile_high=_get(settings, "six_grid_contrast_high", 95.0),
    )


def apply_contrast_sharpen(image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Контраст + різкість: власні відсотки та власна сила (квадрат 5)."""
    result = pipeline.run_auto_contrast(
        image,
        percentile_low=_get(settings, "six_grid_contrast_sharpen_low", 5.0),
        percentile_high=_get(settings, "six_grid_contrast_sharpen_high", 95.0),
    )
    return pipeline.run_sharpen(
        result, strength=_get(settings, "six_grid_contrast_sharpen_strength", 0.4)
    )


def apply_blur_fix(image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Рецепт «для мутного»: висвітлення тіней + авто-контраст + сильна різкість.

    Експериментальний рецепт: параметри коригує користувач
    (six_grid_blur_* у налаштуваннях)."""
    result = shadow_highlight.apply_shadow_highlight(
        image, strength=_get(settings, "six_grid_blur_highlight_strength", 0.5)
    )
    result = pipeline.run_auto_contrast(
        result,
        percentile_low=_get(settings, "six_grid_blur_contrast_low", 5.0),
        percentile_high=_get(settings, "six_grid_blur_contrast_high", 95.0),
    )
    return pipeline.run_sharpen(result, strength=_get(settings, "six_grid_blur_sharpen_strength", 0.7))


def classify_doc_type(image: np.ndarray, settings: dict | None = None) -> str:
    """Тип документа для автофікса з порогами класифікації з налаштувань.

    Викликається на ПОВНОМУ розмірі: класифікація на зменшеній копії тайла
    дає інший тип (пороги std/edge/line_count чутливі до роздільності),
    і превʼю автофікса тоді не відповідає результату після кліку."""
    return doc_classifier.classify(
        image,
        bw_std_thresh=_get(settings, "classify_bw_std_thresh", 20.0),
        edge_ratio_min=_get(settings, "classify_edge_ratio_min", 0.03),
        line_count_min=_get(settings, "classify_line_count_min", 3),
    )


def apply_autofix(image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Автофікс із контрастом six_grid_autofix_contrast та рештою налаштувань пайплайна.

    Тип документа може бути навʼязаний ключем six_grid_forced_doc_type
    (сесія сітки кладе туди тип, визначений на повному розмірі)."""
    result, _status, _log = pipeline.run_autofix(
        image,
        sharpen_strength=_get(settings, "six_grid_autofix_sharpen_strength", 0.4),
        use_perspective=_get(settings, "auto_perspective", False),
        use_hdr=_get(settings, "hdr_in_autofix", True),
        autofix_contrast=_get(settings, "six_grid_autofix_contrast", 0.15),
        contrast_mode=_get(settings, "contrast_mode", "linear"),
        doc_type=_get(settings, "six_grid_forced_doc_type", None),
        bw_binary=_get(settings, "bw_binary", False),
        classify_bw_std_thresh=_get(settings, "classify_bw_std_thresh", 20.0),
        classify_edge_ratio_min=_get(settings, "classify_edge_ratio_min", 0.03),
        classify_line_count_min=_get(settings, "classify_line_count_min", 3),
        settings=settings,
    )
    return result


# Ключ варіанту -> функція рецепта
RECIPE_FUNCTIONS = {
    "sharpen": apply_sharpen,
    "contrast_sharpen": apply_contrast_sharpen,
    "contrast": apply_contrast,
    "blur": apply_blur_fix,
    "autofix": apply_autofix,
}


def build_variant(key: str, image: np.ndarray, settings: dict | None = None) -> np.ndarray:
    """Застосовує рецепт варіанта; невідомий ключ — помилка (помилка розробника)."""
    return RECIPE_FUNCTIONS[key](image, settings)
