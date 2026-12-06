@echo off
setlocal
cd /d "%~dp0"

set "PY=%~dp0.venv\Scripts\python.exe"

if not exist "%PY%" (
  echo Creating Python environment...
  py -3 -m venv .venv
  if errorlevel 1 goto :fail
  "%PY%" -m pip install --upgrade pip
  if errorlevel 1 goto :fail
  "%PY%" -m pip install -r requirements.txt
  if errorlevel 1 goto :fail
)

echo.
echo   LithoOrb is starting at http://127.0.0.1:8765
echo   Close this window or press Ctrl+C to stop the server.
echo.

start "" /b cmd /c "timeout /t 2 >nul & start http://127.0.0.1:8765"
"%PY%" -m uvicorn litho.server:app --host 127.0.0.1 --port 8765
goto :eof

:fail
echo.
echo Setup failed. Make sure Python 3.10+ is installed and available as "py -3".
pause
