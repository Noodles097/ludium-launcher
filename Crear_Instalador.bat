@echo off
setlocal
cd /d "%~dp0"
set "ISCC="
if /i not "%~1"=="--ci" if not "%~1"=="" if exist "%~1" set "ISCC=%~1"
if not defined ISCC for /f "delims=" %%I in ('where ISCC.exe 2^>nul') do if not defined ISCC set "ISCC=%%I"
if not defined ISCC for /f "usebackq delims=" %%I in (`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Buscar_Inno.ps1"`) do if not defined ISCC set "ISCC=%%I"
if not defined ISCC (
 echo No se ha localizado ISCC.exe automaticamente.
 if /i "%~1"=="--ci" goto fail
 set /p "ISCC=Introduce la ruta completa a ISCC.exe: "
)
set "ISCC=%ISCC:"=%"
if not exist "%ISCC%" goto fail
echo Compilador Inno: "%ISCC%"
call Compilar_EXE.bat || goto fail
"%ISCC%" Ludium.iss || goto fail
if not exist "release\Ludium_Setup.exe" goto fail
echo Instalador generado: %CD%\release\Ludium_Setup.exe
if /i not "%~1"=="--ci" pause
exit /b 0
:fail
echo No se ha completado la generacion del instalador.
if /i not "%~1"=="--ci" pause
exit /b 1
