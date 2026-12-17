@echo off
setlocal
cd /d "%~dp0"
set "STEP=Preparar Python 3.12 de 64 bits"
if not exist ".buildvenv\Scripts\python.exe" (
  py -3.12-64 -m venv .buildvenv || goto fail
)
set "PY=.buildvenv\Scripts\python.exe"
"%PY%" -c "import struct; assert struct.calcsize('P')==8" || goto fail
set "STEP=Instalar dependencias"
"%PY%" -m pip install -r requirements.txt pyinstaller==6.16.0 || goto fail
set "STEP=Ejecutar pruebas automatizadas"
"%PY%" -m unittest discover -q || goto fail
set "STEP=Compilar motor Epic"
"%PY%" -m PyInstaller --noconfirm --clean --onedir --name GameVaultWorker --collect-all legendary --collect-all requests --collect-all webview --collect-all pythonnet --distpath dist-worker worker.py || goto fail
set "STEP=Compilar Ludium"
"%PY%" -m PyInstaller --noconfirm --clean --onedir --windowed --name Ludium --hidden-import pystray._win32 --icon ludium.ico --add-data "index.html;." --add-data "console_ocr.ps1;." --collect-all webview --collect-all pythonnet --collect-all howlongtobeatpy --distpath dist desktop.py || goto fail
set "STEP=Copiar y verificar ejecutables"
xcopy /E /I /Y "dist-worker\GameVaultWorker" "dist\Ludium\worker" >nul || goto fail
if not exist "dist\Ludium\worker\GameVaultWorker.exe" goto fail
if not exist "dist\Ludium\Ludium.exe" goto fail
 echo Compilacion finalizada: dist\Ludium\Ludium.exe
exit /b 0
:fail
echo Fallo en la fase: %STEP%
echo Revisa el error mostrado encima.
exit /b 1
