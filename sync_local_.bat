@echo off
chcp 65001 >nul
cd /d "D:\Python\Print_COPY"

:: Перевірка чи є .git (на випадок якщо папка .git видалена)
if not exist ".git" (
    echo Initializing git repository...
    git init
    git remote add origin https://github.com/080user080/photoprint.git
)

:: Перевірка та виправлення гілки: git init створює "master", а на GitHub "main"
for /f %%b in ('git branch --show-current') do set CURRENT_BRANCH=%%b
if "%CURRENT_BRANCH%"=="master" (
    echo Renaming branch "master" to "main"...
    git branch -m master main
)

echo.
echo === Syncing to GitHub ===
echo.

:: Спочатку стягуємо зміни з сервера, щоб уникнути конфліктів після коміту
git pull origin main --allow-unrelated-histories --no-edit

:: Додає ВСЕ: нові, змінені і ВИДАЛЕНІ файли
git add -A

:: Коміт тільки якщо є зміни
set msg=Update: %date% %time%
git commit -m "%msg%"

:: Пуш в main
git push origin main

echo.
echo === Sync complete! ===
echo.
timeout /t 3
