# Ludium 0.26.4 — generación del instalador Windows

1. Cierra GameVault/Ludium. Copia `%LOCALAPPDATA%\GameVault` como respaldo con la aplicación cerrada.
2. En un PC Windows x64, instala Python 3.12 x64 con el launcher `py` (https://www.python.org/downloads/windows/) e Inno Setup 6.3 o posterior (https://jrsoftware.org/isdl.php). Solo el equipo que compila necesita estos programas.
3. Extrae el ZIP completo a una carpeta nueva. Ejecuta `Crear_Instalador.bat`. Requiere Internet para descargar las dependencias de compilación.
4. Si termina correctamente, encontrarás `release\Ludium_Setup.exe`. Comparte ese archivo, no la carpeta de datos personales ni el código con credenciales.
5. Ejecuta el instalador, abre Ludium y comprueba la biblioteca, las fichas, las portadas, el selector de archivos y Epic. Prueba en otro Windows sin Python antes de compartir ampliamente.

El instalador es por usuario, sin permisos de administrador, para Windows 10/11 x64. El runtime de Microsoft Edge WebView2 debe estar instalado (https://developer.microsoft.com/microsoft-edge/webview2/); normalmente ya está disponible. Si falta, instálalo antes de abrir Ludium. No se incluyen las claves API ni se requiere servidor propio. La biblioteca permanece en `%LOCALAPPDATA%\GameVault`, separada de `%LOCALAPPDATA%\Programs\Ludium Launcher`; desinstalar no borra los datos. No ejecutes simultáneamente la versión BAT y la instalada.

El ejecutable no está firmado; SmartScreen puede mostrar un aviso. No desactives la protección de Windows. La compilación Windows y el instalador aún no han sido ejecutados ni validados en este entorno Linux. Las actualizaciones automáticas quedan para una versión posterior; para una nueva compilación se usará el mismo AppId.
