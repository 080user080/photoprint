# MODULES — мапа модулів проєкту

Перед аналізом коду читай цей файл (AGENTS.md §0.2). Нова функція потрапляє в модуль,
який відповідає за її область; якщо відповідного модуля немає — створи новий
(AGENTS.md §4.1), а не нагромаджуй логіку в найбільшому файлі.

## main.py
Точка входу: QApplication, стилі, запуск MainWindow. Мінімальна інтеграційна логіка.

## core/ — ввід/вивід файлів
- `loader.py` — завантаження зображень з конвертацією форматів (JPG/PNG/WEBP/TIFF/HEIC,
  RAW через rawpy) → BGR numpy.
- `saver.py` — збереження зображення у JPG.
- `printer.py` — відправка на друк через priPrinter або системний принтер.

## processing/ — обробка зображень (без Qt-залежностей)
- `pipeline.py` — єдина точка входу для GUI (run_autofix, run_full_auto, ручні корекції).
- `doc_classifier.py` — класифікація типу: bw_document / color_document / photo.
- `autofix.py` — автоматична корекція під фото документів.
- `diagnostics.py` — діагностика зображення (градієнт, контраст, яскравість, розмиття);
  `detect_face` — тонкий делегат до `face_detect.py`.
- `face_detect.py` — детекція обличчя (YuNet через FaceDetectorYN; модель
  models/face_detection_yunet.onnx). Працює з OpenCV 4.x і 5.x; синглтон + lock
  (batch-обробка йде паралельними потоками).
- `perspective.py` — перспективна корекція: авто-детекція, ручна, 4-точковий warp.
- `shadow_remove.py` — видалення градієнтних тіней через background estimation.
- `shadow_highlight.py` — висвітлення тіней (LAB).
- `brightness_contrast.py` — яскравість і контраст, з авто-режимами (перцентилі).
- `sharpen.py` — різкість (Unsharp Mask) + авто-різкість за аналізом blur.
- `hdr.py` — HDR tone mapping.
- `color_cast.py` — корекція кольорового відтінку фону документа.
- `white_background.py` — автоматичне білізнення фону документа.
- `text_mask.py` — детектор текстових/однотонних областей.
- `detail_map.py` — карта деталізації зображення.
- `deskew.py` — вимірювання та виправлення нахилу (HoughLinesP). Викликається
  pipeline після перспективної корекції; формат HoughLinesP нормалізується
  під OpenCV 4.x/5.x.

## gui/ — інтерфейс (PyQt6)
- `main_window.py` — головне вікно: черга, кнопки, фонові задачі. (Великий — декомпозиція
  запланована, TODO.md пріоритет 2.2)
- `preview.py` — прев'ю До/Після, crop-рамка, кружечки перспективи. (Великий — декомпозиція)
- `controls.py` — панель інструментів: слайдери, кнопки, чекбоксі.
- `queue_view.py` — список файлів у черзі.
- `settings_window.py` — вікно налаштувань (редгування settings.ini). (Великий)
- `edit_state.py` — явна модель взаємовиключних режимів редагування.

## batch/ — пакетна обробка
- `batch_processor.py` — пакетна обробка зображень у фоновому потоці.

## config/ — налаштування
- `app_settings.py` — читання та запис config/settings.ini.

## utils/ — утиліти
- `logger.py` — логування у logs/photoprint.log.
- `file_utils.py` — фільтри підтримуваних файлів, збирання файлів з теки.
- `image_utils.py` — утиліти numpy/OpenCV з кешуванням.
- `coord_transform.py` — перетворення координат між повним зображенням та прев'ю.
- `win_drop.py` — Windows drag & drop (WM_DROPFILES).

## scaner/ — автономна утиліта розробника (поза основною програмою)
- `scaner.py` — PyQt6-обгортка генерації контекст-звітів про Python-проєкт.
  Вихід — теки ContextReports_* у корені проєкту. Має власний settings.ini.

## old/ — архів legacy-коду (не імпортується основною програмою)
- `tools/standalone/shadow_remove_gui.py` — старий окремий tkinter-GUI ручного
  тестування видалення тіней; алгоритм у ньому застарів (розійшовся з
  processing/shadow_remove.py). Перенесено з tools/ рішенням розробника 27.12.2026.

## models/
- `face_detection_yunet.onnx` (~227 КБ) — модель детекції обличчя YuNet.
  Завантажена з opencv_zoo через Git LFS (media.githubusercontent), скоммічена
  у репо — рантайм-завантажень немає, програма працює офлайн.

## tests/
- `unit/` — unit-тести (pytest; CI запускає на ubuntu).
- `scenarios/` + `gui_tester.py` — GUI-сценарії, потребують реального desktop (маркер gui).
- `test_images/` — тестові зображення для сценаріїв (беруться як glob *.jpg).
- `conftest.py` — додає корінь проєкту в sys.path, загальні фікстури.

## Куди додавати нову функціональність
- Новий етап обробки → окремий модуль у processing/ + мінімальна інтеграція через pipeline.py.
- Новий елемент GUI → модуль gui/ за відповідальністю.
- Нова налаштування → config/app_settings.py + вікно settings_window.py.
- Спільна допоміжна логіка → utils/, якщо вона справді перевикористовується.

## Межі розміру файлів (AGENTS.md)
До 400 рядків — нову логіку можна додавати; понад 400 — нову функціональність заборонено;
понад 600 — спершу декомпозиція окремим комітом. Станом на грудень 2026 понад 600:
gui/main_window.py, gui/preview.py, gui/settings_window.py, processing/perspective.py,
processing/pipeline.py, processing/shadow_remove.py (декомпозиція — TODO.md 2.2).