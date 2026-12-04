@echo off
rem Start de app zonder PowerShell-scriptbeleid te wijzigen.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
