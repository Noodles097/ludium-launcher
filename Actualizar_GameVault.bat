@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Actualizar_GameVault.ps1"
if errorlevel 1 echo ERROR: No se ha completado la actualizacion.
pause
