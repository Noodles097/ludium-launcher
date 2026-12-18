[Setup]
AppId=LudiumLauncher.LocalDesktop
AppName=Ludium Launcher
AppVersion=0.29.0
DefaultDirName={localappdata}\Programs\Ludium Launcher
DefaultGroupName=Ludium Launcher
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=release
OutputBaseFilename=Ludium_Setup
SetupIconFile=ludium.ico
UninstallDisplayIcon={app}\Ludium.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes
RestartApplications=no
[Languages]
Name: "spanish"; MessagesFile: "compiler:Languages\Spanish.isl"
[Tasks]
Name: "desktopicon"; Description: "Crear un acceso directo en el escritorio"; Flags: unchecked
[Files]
Source: "dist\Ludium\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{autoprograms}\Ludium Launcher"; Filename: "{app}\Ludium.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\Ludium Launcher"; Filename: "{app}\Ludium.exe"; WorkingDir: "{app}"; Tasks: desktopicon
[Run]
Filename: "{app}\Ludium.exe"; Description: "Abrir Ludium Launcher"; Flags: nowait postinstall skipifsilent

