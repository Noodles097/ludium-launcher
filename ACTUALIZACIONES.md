# Ludium 0.27.0 — Actualizaciones

El actualizador usa GitHub Releases como alojamiento de instaladores. No hay servidor Ludium, no se envían bibliotecas ni cuentas y no se necesitan claves API. El origen debe ser un repositorio público que controles y en el que confíes. El kit no incorpora un repositorio ficticio ni publica nada por sí mismo.

## Preparación única (autor del proyecto)
1. Crea un repositorio público en GitHub. Sube únicamente los archivos de esta carpeta GameVault, incluida `.github/workflows/release.yml` y `.gitignore`, a la raíz del repositorio. No subas tu instalación personal, `%LOCALAPPDATA%/GameVault`, claves ni otros archivos ajenos al kit. Revisa antes de publicar.
2. Habilita GitHub Actions en el repositorio. Publica una etiqueta `v0.27.0` en el commit que contiene este kit. Ejemplo desde un clon con Git configurado: `git tag v0.27.0` y `git push origin v0.27.0`.
3. En Actions comprueba que la compilación Windows y las pruebas terminan correctamente. El workflow publica `Ludium_Setup.exe` en Releases, con el repositorio oficial incorporado al ejecutable. Descárgalo e instálalo sobre la versión anterior; compártelo una última vez con quienes tengan una versión anterior a 0.27.
4. Si prefieres compilar esta primera versión localmente, ejecuta Crear_Instalador.bat y configura tu repositorio público en Ajustes > Actualizaciones > Guardar origen. El workflow no se ha ejecutado desde este entorno.

## Siguientes versiones
Actualiza VERSION en updates.py, AppVersion en Ludium.iss, la etiqueta visual en index.html y el título de desktop.py. Confirma los cambios y sube una etiqueta nueva (por ejemplo v0.27.1). Actions compila, prueba y publica el EXE. No hace falta compilarlo en tu PC. GitHub puede imponer cuotas o condiciones; protege tu repositorio y usa 2FA.

## Uso
Ludium comprueba nuevas versiones al arrancar (opcional) y en Ajustes > Actualizaciones. Muestra las notas y pide confirmación antes de descargar y ejecutar el instalador interactivo. Solo acepta versiones estables posteriores, el archivo exacto Ludium_Setup.exe del repositorio configurado y su tamaño y SHA-256 publicados por GitHub. No acepta redirecciones arbitrarias. SHA-256 verifica integridad, no sustituye a la firma digital ni protege contra un repositorio comprometido. No hay instalación silenciosa; SmartScreen puede avisar. La instalación conserva los datos en su ubicación anterior. Si falla la red o la verificación, no se ejecuta el archivo. El actualizador solo instala desde la versión Windows compilada.

## Prueba real
Publica primero v0.27.0 e instálala; publica después una versión superior con cambios reales. Comprueba que se ofrece la actualización, que se abre el instalador y que la biblioteca se mantiene. No se ha probado aún el flujo completo en Windows ni GitHub Actions.
