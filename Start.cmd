@echo off
cd /d "%~dp0"
if exist runtime\python.exe (
  runtime\python.exe nexus.py
) else (
  where py >nul 2>&1
  if errorlevel 1 (python nexus.py) else (py -3 nexus.py)
)
pause
