$ErrorActionPreference = 'SilentlyContinue'
$roots = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, "$env:LOCALAPPDATA\Programs", "$env:LOCALAPPDATA")
foreach ($root in $roots) {
    if (!$root -or !(Test-Path -LiteralPath $root)) { continue }
    foreach ($dir in (Get-ChildItem -LiteralPath $root -Directory -Filter 'Inno Setup*')) {
        $candidate = Join-Path $dir.FullName 'ISCC.exe'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $candidate; exit 0 }
    }
}
$keys = @('HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*')
foreach ($entry in (Get-ItemProperty -Path $keys | Where-Object { $_.DisplayName -like 'Inno Setup*' })) {
    $dirs = @($entry.InstallLocation)
    if ($entry.DisplayIcon -match '^"?([^"\r\n]+?\.exe)') { $dirs += Split-Path -Parent $Matches[1] }
    foreach ($dir in $dirs) {
        if (!$dir) { continue }
        $candidate = Join-Path $dir.Trim('"') 'ISCC.exe'
        if (Test-Path -LiteralPath $candidate -PathType Leaf) { $candidate; exit 0 }
    }
}
exit 1
