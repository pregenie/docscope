#define AppName "DocScope"
#define AppVersion "1.0.0"
[Setup]
AppId={{D42D2131-D11C-477E-99BC-B3A92DB3CDA9}
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={localappdata}\Programs\DocScope
DefaultGroupName=DocScope
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=DocScope-1.0.0-Windows-x64-setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
#if FileExists("icons\docscope.ico")
SetupIconFile=icons\docscope.ico
#endif
UninstallDisplayIcon={app}\DocScope.exe
CloseApplications=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
[Files]
Source: "..\dist\DocScope\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\DocScope"; Filename: "{app}\DocScope.exe"
[Run]
Filename: "{app}\DocScope.exe"; Description: "Open DocScope"; Flags: nowait postinstall skipifsilent
