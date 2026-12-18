# GameVault v0.9.2 — integraciones internas (experimental)

**Actualización:** cierra GameVault, ejecuta Actualizar_GameVault.bat desde el ZIP descomprimido y selecciona la instalación habitual. Inicia con Iniciar_GameVault.bat. La primera vez descarga automáticamente Legendary dentro del entorno privado .venv de GameVault; no instala otro launcher global ni requiere un BAT específico. Si falla la descarga, Steam sigue disponible. Requiere el Python y WebView2 que ya utilizabas. No se toca %LOCALAPPDATA%\GameVault ni las partidas.

**Epic:** Ajustes > Importar biblioteca Epic para reutilizar una sesión existente; si falla por sesión, pulsa Vincular Epic Games. El motor interno intenta abrir su ventana de inicio de sesión gráfica sin consola y, al terminar, importa automáticamente la biblioteca. Si el proveedor no permite el flujo gráfico, muestra un error. Legendary guarda la sesión en su configuración local, sin DPAPI; no se guarda en la base de datos de GameVault. Los juegos que lo requieran siguen utilizando el launcher oficial. No se incluye descarga de juegos por Legendary.

**GOG sin Galaxy:** Ajustes > Vincular GOG sin Galaxy. Inicia sesión en la página de GOG. Cuando termine, copia la URL final del navegador (embed.gog.com/on_login_success?...), pégala únicamente en el campo privado de GameVault y pulsa Vincular e importar. Se intercambia el código por una sesión, y se guarda únicamente el token de renovación cifrado con DPAPI de Windows. La sincronización vuelve a utilizar esa sesión; puedes desvincularla en Ajustes. Alternativamente, Importar biblioteca GOG lee la caché Galaxy si no existe sesión directa. Es una interfaz no oficial y puede cambiar. Para juegos sin instalar se abre la biblioteca web de GOG; no hay instalador directo. Referencia técnica: https://gogapidocs.readthedocs.io/en/latest/auth.html y https://sources.debian.org/src/minigalaxy/1.0.2-1/minigalaxy/api.py/.

**EXE:** Compilar_EXE.bat es una receta de compilación para Windows, no un binario precompilado. Tras abrir GameVault una vez, ciérralo y ejecuta ese BAT si deseas construir la distribución portátil. Conserva toda la carpeta dist\GameVault (incluido worker); el acceso será GameVault.exe. La distribución resultante está diseñada para no requerir Python instalado, aunque sí WebView2. El proceso descarga PyInstaller y empaqueta las dependencias; no se ha probado la compilación Windows. No es necesario compilar para probar esta actualización.

**Validación:** tests locales de Python y sintaxis JS; no se ha ejecutado la autenticación real, las descargas de dependencias ni el empaquetado Windows en el entorno de desarrollo. Legendary es software de terceros (https://github.com/legendary-gl/legendary); se descarga mediante PyPI (https://pypi.org/project/legendary-gl/). Mantén sus avisos de licencia si distribuyes el ejecutable. Xbox sigue pendiente.

---

## Documentación histórica (las instrucciones de arriba tienen prioridad)

# GameVault v0.9 — Epic y GOG (experimental)

Actualiza con Actualizar_GameVault.bat. No borres la carpeta habitual ni %LOCALAPPDATA%/GameVault.

## Epic
Ejecuta Instalar_Epic.bat desde la carpeta habitual (instala legendary-gl en el entorno virtual). En Ajustes pulsa Vincular Epic (Legendary), completa el inicio de sesión oficial que abre Legendary y sigue sus instrucciones en la consola. No compartas códigos ni tokens. Después pulsa Importar biblioteca Epic. Legendary conserva su propia sesión local fuera de la base de GameVault; no está cifrada por DPAPI de GameVault. Puedes revocarla desde Epic o cerrar sesión con Legendary. El botón Abrir Epic solicita apertura mediante el launcher oficial; la instalación de títulos no instalados depende de cómo responda Epic. Los juegos que Legendary no devuelva no se importan.

## GOG
Abre GOG Galaxy, inicia sesión y deja que sincronice tu biblioteca. En GameVault, Ajustes > Importar biblioteca GOG Galaxy. Se lee ProductPurchaseDates y GamePieces de la base local en modo de solo lectura, únicamente identificadores gog_ numéricos. La caché puede estar incompleta o desactualizada. Detectar instalados permite seleccionar los juegos registrados en Windows. Los instalados detectados con un ejecutable válido se lanzan directamente; Abrir GOG para no instalados abre la biblioteca web, no instala directamente. Los juegos no detectados pueden añadirse manualmente.

Sincronizar todo incluye Epic/GOG después de una primera importación correcta. Se conservan estados, notas, ocultos y credenciales Steam. No se agrupan duplicados entre tiendas. No se elimina ninguna entrada por faltar en una sincronización. Las nuevas integraciones requieren validación en Windows con cuentas reales. Xbox queda pendiente.

# v0.8.2 — Biblioteca a pantalla completa

Se elimina el límite de ancho del contenido de 1700 px. La cuadrícula añade columnas automáticamente según el espacio disponible y mantiene los tres tamaños de carátulas. No se modifica la base de datos ni las credenciales. Cierra GameVault antes de actualizar con Actualizar_GameVault.bat.

# Corrección v0.8.1

Los botones Examinar y Buscar en carpeta utilizan el servicio local autenticado para abrir el selector nativo de Windows, sin depender del puente JavaScript de WebView2. Cierra todas las ventanas de GameVault antes de actualizar. Comprueba que el título y el menú lateral muestran v0.8.1. No se modifica la base de datos ni las credenciales.

# Actualización 0.8 — selección de instalaciones

- Examinar utiliza un selector nativo Tk de Windows en un proceso independiente. Si falla, se muestra un error y se puede pegar la ruta completa del EXE. Requiere Python con Tcl/Tk (instalación normal de Windows).
- Detectar instalados muestra candidatos de Steam, Epic y Riot. Marca los deseados y confirma.
- Buscar en carpeta permite elegir una carpeta y buscar EXE recursivamente; no escanea discos enteros. Los ejecutables genéricos quedan desmarcados; no se puede garantizar que sean juegos. Hookshot se propone como Ocarina of Time / Nintendo 64 si su ejecutable contiene Hookshot en el nombre. No detecta ROMs ni configura emuladores automáticamente.
- Inicio y Sincronizar todo actualizan instalaciones ya conocidas sin añadir nuevas instalaciones automáticamente. Las importaciones explícitas de bibliotecas Steam propias y familiares siguen funcionando como antes.
- Actualizar desde 0.7 conserva la base de datos y las credenciales DPAPI en LOCALAPPDATA.
- El selector Windows requiere prueba en Windows; los tests automatizados no abren diálogos gráficos.

# GameVault v0.7 — cuentas persistentes

Cierra GameVault antes de actualizar. Descomprime y ejecuta Iniciar_GameVault.bat, o utiliza Actualizar_GameVault.bat para copiar los archivos a tu instalación existente. No borres %LOCALAPPDATA%\GameVault: contiene la biblioteca y configuración.

En Ajustes > Vincular Steam introduce tu SteamID64 y clave API una última vez, eligiendo Sí para guardarla. Se cifra mediante DPAPI de Windows bajo tu usuario y se conserva en steam.dpapi fuera de la carpeta de instalación. No se envía al navegador como respuesta ni se guarda en SQLite. El botón Sincronizar todo detecta instalaciones, consulta juegos propios y después caché familiar. Los fallos de cada fase se muestran por separado. Desvincular elimina la credencial local sin borrar juegos. Cambiar credenciales con No no sustituye la clave previamente guardada: desvincula primero si no deseas conservarla.

La integración Epic completa, GOG y Xbox quedan pendientes; la detección local existente se mantiene. DPAPI y WebView2 requieren prueba en Windows. El actualizador copia archivos localmente, no descarga nuevas versiones.

---

# GameVault v0.3 — Escritorio

- Pulsa una carátula para abrir la ficha con estado, notas, horas y lanzamiento.
- Oculta herramientas desde la ficha; restaura desde Ocultos. No se desinstalan.
- Cambia el tamaño de las tarjetas en la barra superior.
- Se prueban URLs alternativas de carátulas Steam cuando falla la principal. Epic sigue sin proveedor de carátulas.
- La base de datos existente se migra automáticamente y conserva los estados. Cierra la versión anterior antes de arrancar. Recomendable copiar `%LOCALAPPDATA%\GameVault\library.sqlite3` antes de actualizar.
- Las horas de Steam requieren importar Steam mediante SteamID64 y clave API; no hay seguimiento en tiempo real.

# GameVault 0.2 — launcher personal

## Arranque en Windows 10/11
1. Descomprime todo el ZIP en una carpeta.
2. Si no tienes Python 3.10 o posterior, instálalo desde https://www.python.org/downloads/windows/ (marca Add Python to PATH).
3. Ejecuta `Iniciar_GameVault.bat`. La primera vez se instalará pywebview en un entorno virtual local. Después se abrirá una ventana independiente mediante Microsoft Edge WebView2, sin navegador ni consola permanente. Requiere el runtime WebView2 (https://developer.microsoft.com/microsoft-edge/webview2/).

La aplicación es local: escucha únicamente en 127.0.0.2, usa un token de sesión y conserva los datos en `%LOCALAPPDATA%\GameVault\library.sqlite3`. No utiliza servicios de IA ni envía tu inventario a terceros; las carátulas se solicitan al CDN de Steam. Puedes copiar la base de datos con la app cerrada para hacer una copia de seguridad.

## Funciones
- Steam: detección de instalaciones a través de los manifiestos y carpetas de biblioteca; lanzamiento mediante URI de Steam. Algunos programas auxiliares de Steam pueden aparecer.
- Steam completo: botón Importar Steam, SteamID64 y clave de API propia de https://steamcommunity.com/dev/apikey (si Valve te permite generarla). La visibilidad de los datos de juegos debe permitir la consulta. La clave se usa únicamente en memoria y se envía por HTTPS a Valve, no se guarda en la base de datos. No compartas la clave con ChatGPT. Las horas son las que devuelve Steam. Juegos familiares, ocultos u otras licencias pueden no aparecer.
- Epic: detección experimental de instalaciones mediante manifiestos .item clásicos; lanzamiento mediante URI de Epic. El nuevo launcher puede usar otros formatos. No importa juegos no instalados.
- GOG, Xbox, EA, Ubisoft y otros: alta manual, opcionalmente ruta absoluta al .exe. Xbox también admite `shell:AppsFolder\IdentificadorDeAplicacion` (consulta `Get-StartApps` en PowerShell). El DRM y el cliente original siguen siendo necesarios si el juego los requiere. Los juegos manuales con ruta se marcan instalados sin comprobación automática.
- Estados y notas persistentes; todos los juegos importados empiezan Sin clasificar. Las horas cero no implican que un juego esté pendiente.
- Exportación CSV de toda la biblioteca para compartir con ChatGPT, sin rutas ni claves. No hay integración MCP aún.
- Las carátulas de Steam dependen de la disponibilidad de su CDN; se muestra el nombre si no hay imagen. No se descargan imágenes de otros clientes todavía.

## Limitaciones
Aplicación de escritorio Python + pywebview/WebView2, sin instalador EXE todavía. Se ha elegido esta arquitectura para evitar dependencias y facilitar pruebas. La nueva ventana no se ha probado en Windows; el usuario ya verificó la detección en la versión anterior. No sincroniza licencias de Epic/GOG/Xbox, no fusiona duplicados entre plataformas, no mide sesiones ni ofrece instalación universal. Volver a detectar conserva los registros y estados existentes. El botón Jugar solicita el lanzamiento, no confirma que el juego haya arrancado. Cierra la ventana de GameVault para detener el servidor.

## Desarrollo
`gamevault.py` contiene detección, SQLite, lanzamiento y servidor local. `index.html` es la interfaz. Ejecuta `python -m unittest -v` para las pruebas.

## Actualización desde 0.1
Cierra la versión anterior y descomprime esta en una carpeta nueva. Usa el mismo archivo SQLite de LOCALAPPDATA, conservando estados y notas. No copies ni elimines la base de datos. El nuevo punto de entrada es desktop.py, no gamevault.py.

## v0.5 — Juegos externos y emulación
- Categoría Emulados: selecciona plataforma Emulación al añadir un juego; sistema retro opcional.
- Para Hookshot: Añadir juego, nombre The Legend of Zelda: Ocarina of Time, plataforma Emulación, sistema Nintendo 64, Examinar y seleccionar el ejecutable real de Hookshot. No necesita ROM como argumento si el port ya está configurado. No se modifican archivos ni partidas.
- Otros emuladores: selecciona el ejecutable del emulador y escribe cada argumento en una línea (por ejemplo la ruta completa de la ROM, sin comillas). Los argumentos dependen del emulador. También puedes editar el lanzamiento después desde la ficha.
- Riot: detección de League of Legends y VALORANT en ubicaciones habituales y datos de instalación de Riot. Si no se detecta, añadir manualmente RiotClientServices.exe y los argumentos --launch-product=league_of_legends y --launch-patchline=live (uno por línea).
- Steam completo: Importar todo Steam, SteamID64 y clave Web API. Configura temporalmente los detalles de juegos como públicos y desmarca la opción de mantener privado el tiempo de juego si quieres importar horas. La clave no se guarda. La API puede omitir algunos títulos gratuitos sin jugar u otros tipos de licencias.
- No se incluye escaneo masivo de ROMs ni autodetección de Hookshot. Pruebas reales de Windows pendientes.

## Steam familiar (experimental)
Inicia sesión en Steam en tu navegador y visita https://store.steampowered.com/pointssummary/ajaxgetasyncconfig . Copia solo webapi_token y pégalo en Importar familia Steam. Es una credencial temporal: no la compartas ni la guardes. GameVault la usa únicamente para consultas HTTPS a Steam y no la persiste. Repite cuando quieras actualizar. La interfaz no es pública/documentada y puede cambiar. Steam decide si puedes instalar o jugar. Las entradas antiguamente compartidas se conservan con acceso sin confirmar.

## v0.6 — detección local experimental
Abre la biblioteca del cliente Steam, importa primero tus juegos propios con la API y pulsa Importar familia Steam. No solicita tokens. Lee appcache/librarycache y appinfo.vdf (formatos v40/v41) sin modificar Steam. Los juegos adicionales se etiquetan como posibles familiares: la caché puede contener juegos antiguos o de otras cuentas, y puede omitir juegos no cargados. Steam comprueba la licencia al instalar o jugar. No elimina entradas anteriores. Referencias de formato: https://github.com/xPaw/SteamAppInfo y https://github.com/aesxsc/steam-game-list-exporter.

## v0.9.2 — Epic
Prueba primero Importar biblioteca Epic en Ajustes: reutiliza la sesión anterior. Si falla por autenticación, pulsa Vincular Epic Games. La ventana gráfica del motor se abre sin consola y se importa la biblioteca al finalizar. Si Epic deshabilita su flujo gráfico, se muestra un error en lugar de solicitar un código. No se registran salidas crudas del motor. El inicio de sesión real requiere Windows y una cuenta Epic.

## v0.9.3 – GOG
- Inicio de sesión en una ventana WebView2 independiente, privada y sin API JavaScript de GameVault. El motor detecta la redirección de GOG y guarda la sesión con DPAPI. No hay que copiar la URL. La ventana se cierra al completar la autorización; después se importa la biblioteca.
- Si ya tienes GOG vinculado, pulsa Importar biblioteca GOG para renovar las referencias de imágenes. Se normalizan hashes de imágenes GOG y se prueban varios formatos de portada.
- Se excluyen promociones identificables, REDmod y Game Overlay 2. Los elementos anteriores sin progreso, notas ni instalación se trasladan a Ocultos, no se borran. Las ediciones Amazon Prime/Luna se conservan hasta disponer de una agrupación fiable.
- Autenticación gráfica y disponibilidad real de las imágenes pendientes de verificar en Windows. No se modifica Epic ni Steam.

## v0.9.4
Inicio gráfico Epic dedicado, sin fallback a consola. Si falla, comunicar únicamente el código E19–E26 y su texto. La importación se ejecuta tras verificar la sesión. No requiere volver a configurar Steam ni GOG.

## v0.9.5 — GOG Galaxy
Abre GOG Galaxy, inicia sesión y espera a que sincronice. En GameVault: Ajustes > Importar biblioteca GOG. Solo se leen compras con identificador nativo gog_ y se excluyen variantes Amazon Prime/Luna y promociones por nombre. Las entradas web antiguas que no estén en la caché se ocultan, sin eliminar notas ni estados. Instalar en GOG invoca GalaxyClient.exe con el ID del juego; puede requerir confirmación en Galaxy. No se utiliza el inicio web. La caché puede estar incompleta; revisa Ocultos si falta algo.

### v0.9.7
Migra destinos antiguos de GOG a Galaxy al abrir la base de datos. Para instalar, abre Galaxy con sesión iniciada y usa «Instalar en GOG». Si ves «Abrir GOG», estás ejecutando una interfaz anterior: cierra todas las ventanas y ejecuta Iniciar_GameVault.bat desde la carpeta actualizada. No se requiere importar de nuevo Steam.

### v0.9.8
- Epic: admite títulos e identificadores de los objetos serializados y muestra nombres de campos si falla el análisis.
- GOG: abre Galaxy y su ficha nativa antes de solicitar instalación.
- Las solicitudes de instalación no se registran como partidas iniciadas.

### v0.9.9
Corrige el filtrado de Epic: un juego puede pertenecer simultáneamente a games y applications. Se mantienen los filtros de DLC y Unreal Engine. GOG sin cambios.

### v0.10 — EA App (primera integración parcial)
- Ajustes → Importar EA App: detecta juegos instalados mediante manifiestos XML y registro de Windows. No pide credenciales ni instala dependencias nuevas.
- Si ya tienes EA vinculado en GOG Galaxy, intenta importar también sus entradas de caché en solo lectura, como EA y no como GOG. La caché puede estar incompleta o antigua.
- Los juegos instalados se lanzan con el protocolo origin2 y su contentID. Los no instalados sin contentID no tienen instalación directa todavía. No se marcan como propios ni se distingue aún EA Play.
- La consulta directa de la cuenta EA y la instalación de juegos no instalados quedan pendientes. No se han probado las llamadas a EA App en Windows.


## v0.10.1 — EA
Actualiza, abre EA App y vuelve a importar EA desde Ajustes. Se habilita la solicitud de instalación mediante origin2 y autoDownload. Los identificadores de Galaxy pueden ser distintos de los content ID aceptados por EA; la instalación es experimental. Se ocultan las versiones Trial sin datos personales ni instalación. No se eliminan entradas ni se fusionan ediciones. La importación directa de la cuenta y EA Play siguen pendientes.

## v0.11 — Xbox y PC Game Pass
- Ajustes → Importar PC Game Pass consulta el catálogo público regional ES/es-es, no tu cuenta ni suscripciones. No necesita tokens ni programas adicionales. Tras la primera importación, Sincronizar todo lo actualiza.
- La sección Mis juegos sólo cuenta licencias marcadas como propias; Steam familiar, Emulados, Instalados y PC Game Pass tienen sus propias vistas. Los juegos EA y otros con licencia desconocida aparecen en Licencia sin confirmar (los EA pueden marcarse manualmente como comprados desde su ficha).
- Xbox reconoce instalaciones de títulos del catálogo cuando Microsoft proporciona un PackageFamilyName que coincide con una aplicación registrada de Windows. No detecta necesariamente todos los juegos instalados ni importa todavía compras Xbox fuera del catálogo. Puedes añadirlas manualmente y marcarlas como compradas desde su ficha.
- Abrir en Xbox envía `msxbox://game/?productId=...` al cliente nativo; confirma instalación y licencia allí. No se garantiza una descarga automática. Si la detección local identifica el juego, Jugar abre su AUMID.
- El catálogo no prueba una suscripción activa. Al salir del catálogo, el juego deja de aparecer en PC Game Pass; su progreso, notas y propiedad se conservan. No se importan aún fechas de salida ni EA Play.
- Actualiza mediante Actualizar_GameVault.bat. No se modifica la ubicación de datos ni las credenciales anteriores.

## v0.11.1 — Biblioteca conjunta
La vista inicial Biblioteca incluye juegos propios y Steam familiar (incluidos posibles familiares de la caché), sin títulos exclusivos de Game Pass. Mis juegos conserva la vista de propiedad. Los juegos ocultos y licencias sin confirmar permanecen separados.

## v0.11.2 — Biblioteca y licencias
La biblioteca incluye entradas locales y de EA sin licencia confirmada, emulación y préstamos familiares; el catálogo Game Pass queda separado. El filtro de licencia sustituye la sección anterior. Xbox comprado aún requiere confirmación manual en la ficha; no se consultan las compras de Microsoft.

## v0.11.3 — Compras Xbox PC (asistida)
Ajustes → Añadir compras Xbox PC: introduce los enlaces oficiales de las fichas o los IDs de producto de los juegos que posees y confirma la propiedad. Se consultan metadatos públicos y solo se importan productos con evidencia de compatibilidad PC. No se consultan licencias de la cuenta Microsoft; la propiedad es declarada por el usuario. Algunos juegos PC pueden quedar sin confirmar por falta de metadatos. No se requiere autenticación adicional. Las entradas existentes conservan progreso y suscripción. Amazon no se incorpora en esta versión.

## v0.11.4 — Detección asistida de compras Xbox
Abre Ajustes → Xbox: abrir historial de compras Microsoft. Inicia sesión en la ventana oficial, selecciona el período de pedidos y abre sus detalles si es necesario. Sin cerrar esa ventana, vuelve a GameVault → Ajustes → Xbox: detectar compras del historial. Revisa los candidatos y confirma solo tus compras completadas o canjeadas. No se capturan credenciales ni datos de pago; se leen los enlaces públicos visibles de productos. Si Microsoft no muestra enlaces con identificador, no se puede importar esa página. No es una consulta completa de licencias, no identifica automáticamente reembolsos, ni recorre todas las páginas. Game Pass se mantiene separado.

### v0.11.5
El historial Xbox usa el servicio local autenticado de GameVault en vez del puente JavaScript de pywebview. Sigue siendo una detección asistida de enlaces visibles, no una API de licencias.

### v0.11.6
Si el historial no contiene enlaces, se extraen títulos candidatos del texto visible junto a estados completado/canjeado y se buscan coincidencias exactas en el catálogo público de Microsoft (España). Solo se importan tras revisar y confirmar; no se consultan licencias privadas. Puede omitir títulos, ediciones o pedidos no visibles. Se envían únicamente los títulos candidatos al catálogo de Microsoft. No se guardan detalles de pedidos ni credenciales. 

## v0.12 — Amazon Games, Battle.net y Ubisoft

Importación experimental desde Ajustes, por instalaciones locales y bibliotecas previamente vinculadas a GOG Galaxy (caché de solo lectura). No consulta cuentas en línea ni garantiza todas las compras. Amazon: base local GameInstallInfo.sqlite para instalados; Ubisoft y Battle.net: registro Windows. Los comandos de clientes son experimentales; requieren el cliente oficial registrado. Los resultados sin licencia confirmada se muestran en Biblioteca y pueden marcarse como propios manualmente. No se importan catálogos públicos como compras. No instalar clientes solo para una importación completa: todavía no está implementada la lectura completa de sus cuentas.

Referencias técnicas: https://github.com/JosefNemec/PlayniteExtensions/tree/master/source/Libraries y https://api.playnite.link/docs/manual/gettingStarted/comparisonWithOtherSoftware.html

## v0.13
Categorías personalizadas persistentes desde Mi progreso > Gestionar categorías. Se conservan las categorías originales. HowLongToBeat se consulta bajo demanda desde la ficha; confirmar coincidencia guarda tres estimaciones. El cliente no oficial se prepara automáticamente en el entorno interno. Las horas personales son opcionales y no sobrescriben las importadas. Battle.net amplía detección por comando de desinstalación; no consulta aún todas las licencias. Amazon requiere cliente para detectar instalados o caché Galaxy; la cuenta directa sigue pendiente.

## v0.13.1
- Horas de Steam visibles y actualizables desde la ficha; los valores desconocidos no se convierten en cero.
- HowLongToBeat: búsqueda alternativa de páginas públicas indexadas y lectura de sus datos de duración. Si no responde, se conserva la información anterior y se permite introducir duración manual, identificada como tal. La consulta en vivo depende de servicios externos y no está garantizada.

## v0.13.2 — Portadas personalizadas
Abre la ficha de cualquier juego y pulsa Cambiar portada para seleccionar JPG, PNG o WebP (hasta 15 MB). La imagen se copia en %LOCALAPPDATA%\GameVault\covers y no se sobrescribe al sincronizar. Restaurar portada recupera la imagen de la plataforma. Buscar en SteamGridDB abre una búsqueda externa por título; guarda la imagen y selecciónala desde GameVault. No requiere clave API ni dependencias nuevas.

## v0.14 — Colección de consolas y Luna
Botón Consolas: elige plataforma y formato físico/digital/suscripción. Puedes introducir títulos por lotes o reconocer texto de una foto con Windows OCR (requiere idioma OCR de Windows; revisa los resultados antes de guardar). La biblioteca oficial de PlayStation se abre externamente: no hay sincronización PSN automática ni verificación de compras. Los registros de consola no se lanzan; puedes personalizar sus portadas desde la ficha.
Amazon Luna en Suscripciones: selección inicial de cinco juegos anunciados el 3 de diciembre de 2026 (fuente: https://www.amazongamestudios.com/es-es/news/articles/luna-december-2026). No es un catálogo completo ni se actualiza automáticamente. El botón de catálogo abre el listado oficial incluido con Prime; cada título abre su ficha de Luna. No se cuenta como propiedad, no requiere instalación. Amazon comprueba la disponibilidad, región y suscripción. No confundir con las compras permanentes de Amazon Games.

## v0.23 — avance experimental acumulativo
- Inicio, Descubrir, Lanzamientos, Lista de deseos, Estadísticas.
- Agrupación visual reversible por título normalizado o IGDB; no fusiona registros ni licencias. Revisar coincidencias de ediciones.
- Valoraciones, favoritos, sesiones manuales con inicio/fin; las horas de plataforma se mantienen separadas.
- Servicios API: IGDB (Twitch Client ID y Secret), SteamGridDB, IsThereAnyDeal. Claves opcionales cifradas con DPAPI. No se incluyen claves. Configurar las propias; las llamadas reales necesitan validación.
- IGDB: búsqueda, próximos lanzamientos, mejor valorados, similares de favoritos/completados con metadatos vinculados. Confirmación manual de metadatos. Portadas SGDB seleccionables. ITAD: búsqueda y resumen de precios para España; enlaces de búsqueda a otros comercios sin precios automáticos.
- Copias SQLite al iniciar y manuales en %LOCALAPPDATA%/GameVault/backups, últimas 10. Cerrar la app antes de restaurar manualmente. No incluye credenciales ni archivos de imágenes.
- Pendientes: seguimiento automático de launchers, sincronización masiva de metadatos, caché universal, comparación de marketplaces, alertas, integración ChatGPT, HLTB y plataformas pendientes. No se ha probado en Windows.
- Seguimiento automático limitado a ejecutables lanzados directamente, mientras GameVault permanezca abierto. Los protocolos de tiendas no permiten seguir de forma fiable el proceso en esta versión; usa las sesiones manuales o las horas importadas. No se contabiliza el tiempo de una sesión sin finalizar.

## v0.23.1 — Lanzamientos destacados
- IGDB: hasta 50 juegos futuros por interés previo (hypes), de 3, 6 o 12 meses (12 por defecto), juegos principales, remakes y remasterizaciones. Orden opcional por fecha dentro de la selección. La vista carga automáticamente y conserva sus resultados separados de Descubrir. Requiere las claves IGDB existentes.

## v0.23.2 — Fichas multimedia
- Tráilers de IGDB en reproductor YouTube integrado (sin carga automática).
- Selector, detener, enlace alternativo y capturas de IGDB.
- Fichas de catálogo ampliadas; refrescar metadatos en juegos vinculados anteriormente.
- Reproducción sujeta a permisos de YouTube y compatibilidad real con WebView2. El orden prioriza títulos etiquetados como tráiler oficial, no garantiza la fecha de publicación.

## v0.23.3 — Alertas de deseos
Desde Lista de deseos, utiliza Configurar alertas para fijar precio objetivo, mínimo histórico y avisos de lanzamiento (0/1/7/15/30 días). La campana muestra los avisos persistentes, permite marcar como leídos y consultar incidencias. Las comprobaciones usan IGDB e IsThereAnyDeal (España, EUR); la edición de ITAD puede elegirse manualmente o detectarse por coincidencia exacta única. El aviso de mínimo histórico requiere que el precio actual alcance el mínimo comunicado por el proveedor. Los intervalos son 1/6/12/24 horas mientras GameVault permanece abierto; el aviso de Windows usa un globo del área de notificación, experimental. No hay servicio residente tras cerrar, inicio automático ni alertas de suscripciones todavía. No se consultan precios de marketplaces. Actualiza con el BAT habitual; los datos anteriores se conservan mediante tablas adicionales.


## v0.23.4 — Ofertas
Nueva vista Ofertas: hasta 100 descuentos de ITAD para España, filtros locales por título, precio, coincidencias en biblioteca, mínimos históricos y precio cero. Las recomendaciones dependen de los géneros disponibles y la lista de deseos. Los filtros se aplican a la muestra consultada, no a todo el mercado. En la vista de deseos se consultan también los juegos sin descuento. Descubrir y Lista de deseos muestran precios mediante coincidencia exacta de título o edición ya confirmada en alertas. Las consultas se limitan a dos simultáneas y se reutilizan durante 30 minutos. No se consultan automáticamente precios de Eneba ni Instant Gaming. No se modifica la base de datos.

## v0.24 — Configuración inicial y cuentas

- Nuevo asistente «Conectar cuentas», accesible también después del primer inicio.
- Detección local de SteamID64 desde `loginusers.vdf`; no se leen contraseñas ni tokens.
- Consulta experimental del perfil público de Steam en formato XML, sin clave API. Puede no estar disponible. Los nuevos registros no se consideran compras verificadas y la detección familiar requiere la importación oficial previa. Si ya existe una clave guardada, esta conserva prioridad en la sincronización.
- Los proveedores de metadatos siguen usando las claves personales guardadas. No se distribuyen claves compartidas ni existe aún un servidor central desplegado.
- Las conexiones Epic, GOG, EA, Ubisoft y Game Pass reutilizan los métodos ya disponibles. La pantalla no garantiza acceso a licencias privadas.

## v0.24.2 — Ajuste visual de interfaz
Cabecera con cinco controles, menús de sincronización/importación/alta, ajustes agrupados, accesos de sistema y acciones contextuales. No cambia la base de datos ni los proveedores. Las copias de seguridad conservan su alcance anterior.

## v0.25 — Ludium: inicio renovado y servidor compartido

- Identidad Ludium, logotipo vectorial, iconos coherentes y portada destacada basada en tu colección. Actividad reciente agrupada visualmente, accesos a biblioteca e indicadores de títulos, sin alterar registros ni licencias.
- Servicios API separados en servidor compartido (opcional) y claves personales (avanzado). Las credenciales locales existentes tienen prioridad.
- Gateway privado de referencia incluido; no alojado. Consulta `SERVIDOR_LUDIUM.md`. No se incluyen secretos ni URL de producción.
- Conservamos `%LOCALAPPDATA%\GameVault`, los BAT y los nombres internos para compatibilidad con las instalaciones anteriores. Actualiza con `Actualizar_GameVault.bat`.

## v0.25.1 — Local First
Sin servidor compartido: las credenciales personales existentes se conservan y cualquier configuración antigua de servidor se ignora. En Biblioteca > Completar carátulas se consultan hasta 100 juegos de PC sin URL de portada por ejecución, mediante Steam Store (interfaz pública no oficial) y su CDN. La coincidencia por título debe ser exacta y única; no se confunden ediciones de consola. En cada ficha se puede intentar recuperar una portada incluso cuando la URL original falla. Las portadas automáticas se guardan en la carpeta local covers y no sustituyen portadas personalizadas ni los datos originales. IGDB, SteamGridDB e ITAD siguen siendo opcionales. LaunchBox queda pendiente de aclarar condiciones de uso para terceros. No se garantiza disponibilidad de todos los títulos ni de las interfaces de Steam.

## v0.25.2 — Tutorial de APIs opcionales
En Ajustes > Cuentas y servicios > Servicios de metadatos y precios > Configurar APIs se incluyen guías desplegables, enlaces oficiales y los campos de cada proveedor. El estado indica presencia de credenciales, no validación remota. Los campos vacíos conservan los valores existentes. No se modifica la base de datos ni el sistema de cifrado.

## v0.26.4 — Ofertas y regalos
GamerPower sin clave, atribución mediante enlace activo, caché en memoria de 15 minutos (actualización manual limitada a una consulta por minuto). Filtra juegos, acceso temporal detectado por texto y otros contenidos; comprueba condiciones de cada promoción. Coincidencias por título normalizado, no por licencia comprobada. Reclamados manuales y avisos locales persistentes, sin confirmar canjes. Avisos de regalos y vencimiento (24 h) configurables en Notificaciones, con el intervalo existente mientras Ludium esté abierto. Tiendas en ventanas WebView2 sin puente JS de Ludium, con enlace externo alternativo; no se garantiza que cada tienda admita navegación integrada. ITAD sigue siendo opcional. Para actualizar una instalación EXE, cierra Ludium, genera el instalador con Crear_Instalador.bat y ejecuta release/Ludium_Setup.exe sin desinstalar.

## v0.27.0 — Actualizaciones
Consulta ACTUALIZACIONES.md para configurar GitHub Releases y compilación automática en Windows.

## v0.28.0 — Inicio, fichas y segundo plano

- Inicio: acceso directo a Jugar en tarjetas de títulos instalados.
- Fichas reorganizadas por secciones y cierre superior en próximos lanzamientos.
- Centro de notificaciones con filtros y preferencias.
- Inicio opcional con Windows, bandeja y comprobaciones en segundo plano; el cierre a bandeja está desactivado por defecto.
- Carga inicial diferida, paginación y búsqueda con espera breve. Se priorizan las carátulas locales.
- Instalación sobre v0.27.0 mediante Ajustes > Actualizaciones. Las pruebas automatizadas no sustituyen una prueba de uso real en Windows.

## Ludium v0.29.0 — Datos y rendimiento

- Copias automáticas diarias de la biblioteca, progreso, metadatos, carátulas guardadas y preferencias compatibles. Conserva las siete automáticas más recientes, además de las manuales y de recuperación.
- Restauración desde Ajustes > Datos y biblioteca > Copias de seguridad. Antes de restaurar, se crea una copia de recuperación y se cierra Ludium. Abre de nuevo para aplicar la copia.
- Caché persistente de imágenes de proveedores compatibles (hasta 512 MiB), con indicador de espacio y limpieza desde Ajustes.
- Menos comprobaciones en reposo y menos escrituras redundantes de metadatos.
- Historial local de versiones desde Ajustes > Actualizaciones.

Las claves y sesiones de las tiendas, las partidas guardadas, el inicio automático con Windows y el origen de actualizaciones no se restauran. Las copias anteriores de SQLite se conservan; el nuevo panel gestiona las copias ZIP. La actualización conserva los datos y no exige desinstalar.

## Ludium v0.30.0 — Tu actividad

- Estadísticas rediseñadas: tiempo de juego registrado, sesiones, juegos distintos y días activos en los últimos 7, 30 o 90 días. Gráfica diaria y juegos más jugados.
- Historial paginado con registro manual de sesiones pasadas, edición de fecha y duración y eliminación de sesiones sin quitar juegos.
- Si Ludium se cierra durante una sesión, al volver a abrirla queda pendiente de revisión; no se contabiliza el tiempo que la aplicación estuvo cerrada.
- Desde las fichas: tiempo registrado en Ludium, inicio y fin de sesión manual, registro de tiempo y acceso a las estadísticas del juego.
- Biblioteca: filtro de favoritos, orden por nombre, último lanzamiento, horas de plataforma o manuales conocidas, tiempo registrado en Ludium y valoración. Búsqueda sin distinguir tildes.
- Más imágenes de ofertas y portadas alternativas usan la caché cuando el proveedor es compatible.

Las horas de plataforma no se suman a las sesiones locales. El seguimiento automático sigue limitado a ejecutables lanzados directamente y puede medir un proceso intermediario; para clientes de tiendas, consolas o sesiones fuera de Ludium, usa el registro manual. Las sesiones interrumpidas requieren revisión. Mantiene datos, cuentas y copias existentes.
