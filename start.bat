@echo off
rem Start Tidox companion services (resolver + screen streamer).
rem Usage: start.bat [phone-ip]
rem   start.bat 192.168.137.105
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
