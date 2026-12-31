@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -u start_wardlight.py
if errorlevel 1 pause
