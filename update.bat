@echo off
setlocal
cd /d "%~dp0"

echo LithoOrb update
echo ===============

where git >nul 2>&1
if errorlevel 1 (
  echo ERROR: git is not installed or not on PATH.
  echo Install Git for Windows, then run this again.
  pause
  exit /b 1
)

if not exist ".git" (
  echo ERROR: This folder is not a git repository.
  echo Download the latest release and replace files manually, or clone the repo.
  pause
  exit /b 1
)

echo.
echo Pulling latest changes from git...
git pull
if errorlevel 1 goto :fail

set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo.
  echo No virtual environment found. Creating .venv...
  py -3 -m venv .venv
  if errorlevel 1 goto :fail
)

echo.
echo Installing/updating Python dependencies...
"%PY%" -m pip install --upgrade pip
if errorlevel 1 goto :fail
"%PY%" -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo.
echo Update complete. Run run.bat to start LithoOrb (restart if it was already running).
echo.
pause
exit /b 0

:fail
echo.
echo Update failed. Check the messages above.
pause
exit /b 1