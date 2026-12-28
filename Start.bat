@echo off
rem PhotoPrint launcher. With --backup: commit, pull --rebase, push.
rem ASCII only on purpose: cmd.exe breaks on UTF-8 text in batch files.
cd /d "%~dp0"
if errorlevel 1 goto fail
if /i "%~1"=="--backup" goto backup
if exist ".venv\Scripts\python.exe" goto run_venv
python main.py
exit /b %ERRORLEVEL%
:run_venv
".venv\Scripts\python.exe" main.py
exit /b %ERRORLEVEL%
:backup
echo === Commit and push to GitHub ===
if exist ".git" goto backup_have_git
echo ERROR: no .git repository here.
goto backup_fail
:backup_have_git
set CURBR=
for /f "delims=" %%b in ('git branch --show-current') do set CURBR=%%b
if "%CURBR%"=="main" goto backup_branch_ok
echo ERROR: current branch is not main.
echo Current branch: %CURBR%
goto backup_fail
:backup_branch_ok
git add -A
if errorlevel 1 goto backup_fail
git diff --cached --quiet
if errorlevel 1 goto backup_commit
echo No changes to commit.
goto backup_pull
:backup_commit
git commit -m "auto: backup %date% %time%"
if errorlevel 1 goto backup_fail
:backup_pull
echo Pulling remote changes...
git pull --rebase origin main
if errorlevel 1 goto backup_fail_pull
echo Pushing to GitHub...
git push origin main
if errorlevel 1 goto backup_fail_push
echo.
echo === Done ===
ping -n 4 127.0.0.1 >nul
exit /b 0
:backup_fail_pull
echo.
echo ERROR: pull --rebase failed.
echo Resolve conflicts manually, then run this script again.
goto backup_fail
:backup_fail_push
echo.
echo ERROR: push failed. Nothing was sent.
echo Check network and remote state, then run this script again.
goto backup_fail
:backup_fail
echo.
echo === Backup FAILED ===
ping -n 4 127.0.0.1 >nul
exit /b 1
:fail
echo.
echo === FAILED ===
ping -n 4 127.0.0.1 >nul
exit /b 1
