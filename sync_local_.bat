@echo off
rem Sync local repository to GitHub origin main.
rem Safe order: commit local changes first, then rebase on remote, then push.
rem ASCII only on purpose: cmd.exe breaks on UTF-8 text in batch files.
cd /d "%~dp0"
if errorlevel 1 goto fail
if exist ".git" goto have_git
echo No .git found. Initializing repository...
git init
if errorlevel 1 goto fail
git remote add origin https://github.com/080user080/photoprint.git
if errorlevel 1 goto fail
git branch -m master main 2>nul
:have_git
set CURBR=
for /f "delims=" %%b in ('git branch --show-current') do set CURBR=%%b
if "%CURBR%"=="main" goto branch_ok
goto branch_fail
:branch_ok
echo === Syncing to GitHub ===
git add -A
if errorlevel 1 goto fail
git diff --cached --quiet
if errorlevel 1 goto do_commit
echo No changes to commit.
goto do_pull
:do_commit
git commit -m "Update: %date% %time%"
if errorlevel 1 goto fail
:do_pull
echo Pulling remote changes...
git pull --rebase --allow-unrelated-histories origin main
if errorlevel 1 goto fail_pull
echo Pushing to GitHub...
git push origin main
if errorlevel 1 goto fail_push
echo.
echo === Sync complete! ===
echo.
timeout /t 3 /nobreak >nul 2>nul
exit /b 0
:branch_fail
echo ERROR: current branch is not main.
echo Current branch: %CURBR%
goto fail
:fail_pull
echo.
echo ERROR: pull --rebase failed.
echo Resolve conflicts manually, then run this script again.
goto fail
:fail_push
echo.
echo ERROR: push failed. Nothing was sent.
echo Check network and remote state, then run this script again.
goto fail
:fail
echo.
echo === Sync FAILED ===
timeout /t 5 /nobreak >nul 2>nul
exit /b 1
