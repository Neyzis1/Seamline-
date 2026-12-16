@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    echo Install Python 3.11 or newer from python.org, then run this file again.
    pause
    exit /b 1
  )
  py -3 -m venv .venv
  if errorlevel 1 goto failed
)
if not exist ".venv\.dependencies-ready" (
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto failed
  type nul > ".venv\.dependencies-ready"
)
".venv\Scripts\python.exe" launch.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Seamline could not start. See the error above.
pause
exit /b 1
