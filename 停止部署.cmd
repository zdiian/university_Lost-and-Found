@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0deploy.ps1" -Action Stop
if errorlevel 1 (
    pause
    exit /b 1
)
