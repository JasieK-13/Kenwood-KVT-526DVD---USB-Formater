@echo off
cd /d "%~dp0"
if exist "KenwoodConverter.exe" (start "" "KenwoodConverter.exe" & exit /b)
py -3 KenwoodConverter.py
if errorlevel 1 pause
