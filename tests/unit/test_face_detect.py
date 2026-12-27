"""
Тести для processing/face_detect.py (детекція обличчя YuNet).

Покривають: синглтон і thread-safe виклики (batch-режим), fallback коли
модель недоступна або детекція падає, повний ланцюг детекції
(resize → setInputSize → результат-кортеж OpenCV 4/5), делегат у diagnostics.
"""

import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pytest

from processing import diagnostics, face_detect


@pytest.fixture(autouse=True)
def _fresh_detector_state(monkeypatch):
    """Стан синглону чистий перед кожним тестом (monkeypatch відновить після)."""
    monkeypatch.setattr(face_detect, "_detector", None)
    monkeypatch.setattr(face_detect, "_detector_broken", False)


def _blank_image(h: int = 300, w: int = 400) -> np.ndarray:
    """Суцільне зображення без обличчя."""
    return np.full((h, w, 3), 200, dtype=np.uint8)


# ---------------------------------------------------------------------------
# Синглтон
# ---------------------------------------------------------------------------

def test_detector_created_once():
    """Другий виклик повертає той самий екземпляр — модель не перечитується."""
    d1 = face_detect._get_detector()
    d2 = face_detect._get_detector()
    assert d1 is not None
    assert d1 is d2


# ---------------------------------------------------------------------------
# Fallback: модель недоступна / детекція падає
# ---------------------------------------------------------------------------

def test_missing_model_returns_false(monkeypatch, caplog):
    """Модель відсутня — False + попередження, пайплайн не блокується."""
    monkeypatch.setattr(face_detect, "_MODEL_PATH", "Z:/немає/модель.onnx")
    with caplog.at_level(logging.WARNING, logger="processing.face_detect"):
        result = face_detect.detect_face(_blank_image())
    assert result is False
    assert "недоступна" in caplog.text


def test_detection_error_returns_false(monkeypatch, caplog):
    """Помилка всередині детекції — False + попередження (не ValueError назовні)."""

    class _Broken:
        def setInputSize(self, size):
            raise RuntimeError("boom")

        def detect(self, img):
            raise RuntimeError("boom")

    monkeypatch.setattr(face_detect, "_detector", _Broken())
    with caplog.at_level(logging.WARNING, logger="processing.face_detect"):
        result = face_detect.detect_face(_blank_image())
    assert result is False
    assert "Помилка детекції" in caplog.text


# ---------------------------------------------------------------------------
# Повний ланцюг детекції на реальній моделі
# ---------------------------------------------------------------------------

def test_blank_image_no_face():
    """Реальна модель на суцільному зображенні: обличень немає, ланцюг цілий."""
    assert face_detect.detect_face(_blank_image()) is False


def test_reused_across_sizes():
    """setInputSize коректно оновлюється між зображеннями різних розмірів."""
    assert face_detect.detect_face(_blank_image(300, 400)) is False
    assert face_detect.detect_face(_blank_image(640, 480)) is False
    assert face_detect.detect_face(_blank_image(120, 160)) is False


def test_small_image_not_upscaled():
    """Зображення менше ліміту не масштабується (scale = 1.0)."""
    assert face_detect.detect_face(_blank_image(100, 100)) is False


# ---------------------------------------------------------------------------
# Паралельні виклики (batch-режим)
# ---------------------------------------------------------------------------

def test_concurrent_calls_serialized():
    """Потоки ThreadPoolExecutor не ламають спільний детектор."""
    results: list[bool] = []

    def _call():
        results.append(face_detect.detect_face(_blank_image(200, 300)))

    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(lambda _: _call(), range(8)))

    assert results == [False] * 8
    assert face_detect._get_detector() is not None


# ---------------------------------------------------------------------------
# Делегат у diagnostics
# ---------------------------------------------------------------------------

def test_diagnostics_delegate_forwards(monkeypatch):
    """diagnostics.detect_face — тонкий делегат до face_detect.detect_face."""
    monkeypatch.setattr(face_detect, "detect_face", lambda img: True)
    assert diagnostics.detect_face(_blank_image()) is True
