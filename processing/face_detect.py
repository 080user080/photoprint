"""
Детекція обличчя через нейромрежу YuNet (OpenCV FaceDetectorYN).

Використовується як захист від авто-видалення тіней на документах з
портретним фото (паспорт, посвідчення, студентський). Працює з OpenCV
4.x і 5.x — на відміну від старого Haar CascadeClassifier (прибраний
в OpenCV 5).

Модель: models/face_detection_yunet.onnx (~227 КБ), комітиться в репо,
завантажень у рантаймі немає. Якщо модель відсутня або сталася помилка
детекції — повертає False (не блокує пайплайн).
"""

import logging
import os
import threading

import cv2
import numpy as np

logger = logging.getLogger(__name__)

# Константи детекції обличчя
FACE_DETECT_MAX_DIM = 400          # зменшуємо для швидкості (замірено ~3 мс)
FACE_SCORE_THRESHOLD = 0.6         # поріг впевненості YuNet
FACE_NMS_THRESHOLD = 0.3
FACE_TOP_K = 5000

_MODEL_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "models",
    "face_detection_yunet.onnx",
)

# Синглтон-детектор + lock: пакетна обробка йде паралельними потоками
# (ThreadPoolExecutor у batch_processor), setInputSize/detect на спільному
# екземплярі мусять бути серіалізовані. Заміри: завантаження моделі 4 мс
# (один раз), детекція ~3 мс на виклик.
_detector = None
_detector_broken = False
_detector_lock = threading.Lock()


def _get_detector():
    """Лениво створює детектор YuNet. None — якщо модель відсутня/пошкоджена."""
    global _detector, _detector_broken
    if _detector is not None or _detector_broken:
        return _detector
    try:
        _detector = cv2.FaceDetectorYN_create(
            _MODEL_PATH,
            "",
            (FACE_DETECT_MAX_DIM, FACE_DETECT_MAX_DIM),
            FACE_SCORE_THRESHOLD,
            FACE_NMS_THRESHOLD,
            FACE_TOP_K,
        )
    except Exception:
        _detector_broken = True
        logger.warning(
            "Модель детекції обличчя недоступна (%s) — перевірку обличчя пропускаю",
            _MODEL_PATH,
            exc_info=True,
        )
    return _detector


def detect_face(image: np.ndarray) -> bool:
    """
    Повертає True якщо знайдено хоча б одне обличчя.

    Зменшує зображення до FACE_DETECT_MAX_DIM по більшій стороні (швидкість).
    Детектор створюється один раз; виклик thread-safe (lock).
    """
    h, w = image.shape[:2]
    scale = min(FACE_DETECT_MAX_DIM / max(h, w), 1.0)
    if scale < 1.0:
        small = cv2.resize(
            image,
            (int(w * scale), int(h * scale)),
            interpolation=cv2.INTER_AREA,
        )
    else:
        small = image

    with _detector_lock:
        detector = _get_detector()
        if detector is None:
            return False
        try:
            detector.setInputSize((small.shape[1], small.shape[0]))
            result = detector.detect(small)
            faces = result[1] if isinstance(result, tuple) else result
            return faces is not None and len(faces) > 0
        except Exception:
            logger.warning(
                "Помилка детекції обличчя — перевірку обличчя пропускаю",
                exc_info=True,
            )
            return False