@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" editor.py
) else (
  py -3.14 editor.py
)
if errorlevel 1 pause
