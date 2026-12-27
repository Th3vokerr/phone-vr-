@echo off
rem Stop all running Tidox companion instances (resolver + sender + ffmpeg).
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1" %*
if errorlevel 1 pause
