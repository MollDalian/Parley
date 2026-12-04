@echo off
rem Stopt de app die met start.cmd is gestart.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop.ps1" %*
if errorlevel 1 pause
