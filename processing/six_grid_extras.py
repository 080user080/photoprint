"""
Додаткові обробки поверх рецептів сітки «шість квадратів».

Extras — набір ручних обробок панелі інструментів (тіні, яскравість,
контраст, різкість, HDR, Ч/Б), які користувач вмикає для конкретного
тайтла поверх його рецепта, із власними значеннями. Зберігається одним
рядком налаштувань на варіант: ``six_grid_<варіант>_extras``, формат —
``ім'я=значення;...``, напр. ``brightness=0.3;sharpen_strength=0.8;grayscale=1``.

Порожній / відсутній рядок = extras немає: тайтл поводиться як раніше
(рецепт + живі повзунки програми). Невідомі імена й биті значення в
рядку ігноруються — так само, як решта програми ставиться до застарілих
ключів конфігу. Значення клампяться у діапазони панелі інструментів.
"""

# Імена обробок у порядку панелі інструментів (ключі ControlsPanel.values()).
EXTRA_NAMES = (
    "shadow_highlight",
    "brightness",
    "contrast",
    "sharpen_strength",
    "hdr_strength",
    "grayscale",
)

# Діапазони значень панелі інструментів (gui/controls.py) — власник чисел тут,
# щоб чиста логіка клампила без залежності від GUI.
_RANGES = {
    "shadow_highlight": (0.0, 2.0),
    "brightness": (-1.0, 1.0),
    "contrast": (-1.0, 1.0),
    "sharpen_strength": (0.0, 1.0),
    "hdr_strength": (0.0, 1.0),
}


def _clamp(name: str, value: float) -> float:
    low, high = _RANGES[name]
    return max(low, min(high, value))


def parse_extras(text) -> dict:
    """Рядок extras → словник увімкнених обробок ({ім'я: значення}; grayscale → True).

    Порожній/None ввід, невідомі імена, биті значення — ігноруються.
    """
    result = {}
    if not text or not isinstance(text, str):
        return result
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk or "=" not in chunk:
            continue
        name, _, raw = chunk.partition("=")
        name = name.strip()
        raw = raw.strip()
        if name not in EXTRA_NAMES:
            continue
        if name == "grayscale":
            if raw in ("1", "true", "True"):
                result[name] = True
            continue
        try:
            result[name] = _clamp(name, float(raw))
        except ValueError:
            continue
    return result


def format_extras(values: dict) -> str:
    """Словник увімкнених обробок → рядок extras (порожній словник → порожній рядок)."""
    parts = []
    for name in EXTRA_NAMES:
        if name not in values:
            continue
        if name == "grayscale":
            if values[name]:
                parts.append("grayscale=1")
        else:
            parts.append(f"{name}={_clamp(name, float(values[name])):g}")
    return ";".join(parts)


def extras_for_variant(settings: dict | None, variant_key: str) -> dict:
    """Extras варіанта з налаштувань (нема ключа — порожній словник)."""
    if not settings:
        return {}
    return parse_extras(settings.get(f"six_grid_{variant_key}_extras", ""))


def effective_values(settings: dict | None, variant_key: str, base_vals: dict) -> dict:
    """Живі повзунки програми, перекриті extras цього варіанта.

    Неввімкнені обробки лишаються живими значеннями — тож без extras
    результат рівний копії base_vals (стара поведінка тайтлів)."""
    vals = dict(base_vals)
    vals.update(extras_for_variant(settings, variant_key))
    return vals
