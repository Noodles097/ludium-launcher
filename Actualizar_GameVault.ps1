$ErrorActionPreference = 'Stop'
try {
    Add-Type -AssemblyName System.Windows.Forms
    $source = (Get-Item -LiteralPath $PSScriptRoot).FullName
    $dialog = New-Object System.Windows.Forms.FolderBrowserDialog
    $dialog.Description = 'Selecciona la carpeta habitual de GameVault (contiene desktop.py)'
    if ($dialog.ShowDialog() -ne [System.Windows.Forms.DialogResult]::OK) { exit 1 }
    $dest = (Get-Item -LiteralPath $dialog.SelectedPath).FullName
    if ($source -eq $dest) { throw 'Selecciona la instalacion anterior, no la carpeta de descarga.' }
    if (!(Test-Path -LiteralPath (Join-Path $dest 'desktop.py')) -or !(Test-Path -LiteralPath (Join-Path $dest 'gamevault.py'))) { throw 'La carpeta seleccionada no contiene GameVault.' }
    Write-Host "Origen: $source"
    Write-Host "Destino: $dest"
    Write-Host 'Cierra todas las ventanas de GameVault antes de continuar.'
    if ((Read-Host 'Escribe SI para actualizar') -ne 'SI') { exit 1 }
    $files = @('updates.py','test_updates.py','giveaways.py','test_giveaways.py','Buscar_Inno.ps1','Crear_Instalador.bat','Ludium.iss','ludium.ico','INSTALADOR.md','local_covers.py','test_local_covers.py','onboarding.py','test_onboarding.py','alerts.py','test_alerts.py','smart.py','test_smart.py','luna.py','test_luna.py','console_ocr.ps1','test_console.py','progress.py','test_progress.py','extra_stores.py','test_extra_stores.py','gamevault.py','ea_store.py','test_ea_store.py','xbox_store.py','test_xbox_store.py','stores.py','epic_login.py','gog_direct.py','worker.py','Compilar_EXE.bat','steam_cache.py','credentials.py','desktop.py','index.html','README.md','test_gamevault.py','test_stores.py','test_gog_direct.py','requirements.txt','Iniciar_GameVault.bat','Actualizar_GameVault.bat','Actualizar_GameVault.ps1')
    foreach ($file in $files) { if (!(Test-Path -LiteralPath (Join-Path $source $file) -PathType Leaf)) { throw "Falta archivo de origen: $file" } }
    foreach ($file in $files) {
        $from = Join-Path $source $file; $to = Join-Path $dest $file
        Copy-Item -LiteralPath $from -Destination $to -Force
        if ((Get-FileHash -LiteralPath $from).Hash -ne (Get-FileHash -LiteralPath $to).Hash) { throw "Error de verificacion: $file" }
    }
    Write-Host 'Actualizacion v0.27.0 verificada archivo por archivo.' -ForegroundColor Green
    Write-Host "Se abrira GameVault desde: $dest"
    Start-Process -FilePath (Join-Path $dest 'Iniciar_GameVault.bat') -WorkingDirectory $dest
} catch { Write-Host $_.Exception.Message -ForegroundColor Red; exit 1 }
