@echo off
cd /d "%~dp0"
where py >nul 2>&1
if errorlevel 1 (
 python Reset-owner-password.py
) else (
 py -3 Reset-owner-password.py
)
pause
