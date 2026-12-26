@echo off
chcp 65001 >nul
cd /d "D:\Python\Print_COPY"

if /i "%~1"=="--backup" goto :backup

:: Запуск через проєктне середовище .venv; якщо його немає — системний python
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py
) else (
    python main.py
)
exit /b %ERRORLEVEL%

:backup
echo === Коміт і пуш на GitHub ===
git add -A
git diff --cached --quiet
if errorlevel 1 (
    git commit -m "auto: backup %date% %time%"
) else (
    echo Немає змін для коміту.
)
git push origin main
echo.
echo === Готово ===
ping -n 4 127.0.0.1 >nul