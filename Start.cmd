@echo off
cd /d "%~dp0"
if exist NEXUS.exe (
  start "" NEXUS.exe
  exit /b
)
where py >nul 2>&1
if errorlevel 1 (python desktop.py) else (py -3 desktop.py)
if errorlevel 1 (
  echo Install Python 3.10-3.13 x64 and run python -m pip install -r requirements.txt
  pause
)
