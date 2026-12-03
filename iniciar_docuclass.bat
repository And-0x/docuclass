@echo off
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0preparar_y_ejecutar.ps1"
if errorlevel 1 pause
