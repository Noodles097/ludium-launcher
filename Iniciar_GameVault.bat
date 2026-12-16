@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  where py >nul 2>nul
  if errorlevel 1 (
    python -m venv .venv
  ) else (
    py -3 -m venv .venv
  )
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import webview" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install pywebview==5.4
  if errorlevel 1 goto failed
)
".venv\Scripts\python.exe" -c "import legendary.cli" >nul 2>nul
if errorlevel 1 (
  echo Preparando el motor interno de Epic Games en la carpeta de GameVault...
  ".venv\Scripts\python.exe" -m pip install legendary-gl==0.21.1
  if errorlevel 1 (
    echo No se pudo preparar Epic. GameVault se abrira igualmente; vuelve a iniciar con Internet para reintentar.
    pause
  )
)
".venv\Scripts\python.exe" -c "import howlongtobeatpy" >nul 2>nul
if errorlevel 1 (
  ".venv\Scripts\python.exe" -m pip install howlongtobeatpy==1.0.24
)
start "GameVault" ".venv\Scripts\pythonw.exe" "%~dp0desktop.py"
exit /b 0
:failed
echo No se pudo preparar GameVault. Comprueba Python y la conexion a Internet.
pause
exit /b 1
