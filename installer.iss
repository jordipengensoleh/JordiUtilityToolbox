; Inno Setup Script for JORDI All-in-One Diagnostic & Utility Toolbox (Desktop GUI v3.0)
; Created By: Jordi Si Kasep Soleh

[Setup]
AppId={{8D4F6A21-7C1B-4F89-B23A-9C7A1F202601}
AppName=JORDI All-in-One Toolbox
AppVersion=3.0.0
AppVerName=JORDI All-in-One Toolbox v3.0.0
AppPublisher=Jordi Si Kasep Soleh
DefaultDirName={autopf}\JORDI Toolbox
DefaultGroupName=JORDI Toolbox
AllowNoIcons=yes
OutputDir=dist
OutputBaseFilename=JORDI_Toolbox_Setup
SetupIconFile=assets\jordi_panda.ico
UninstallDisplayIcon={app}\JORDI_Toolbox_GUI.exe
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ChangesAssociations=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\JORDI_Toolbox_GUI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "assets\*"; DestDir: "{app}\assets"; Flags: ignoreversion
Source: "JORDI_Toolbox_Guide.html"; DestDir: "{app}"; Flags: ignoreversion
Source: "README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\JORDI All-in-One Toolbox"; Filename: "{app}\JORDI_Toolbox_GUI.exe"; WorkingDir: "{app}"; IconFilename: "{app}\JORDI_Toolbox_GUI.exe"; IconIndex: 0; AppUserModelID: "JordiSiKasepSoleh.JordiToolbox.3.0"
Name: "{group}\Panduan Lengkap (HTML Guide)"; Filename: "{app}\JORDI_Toolbox_Guide.html"
Name: "{group}\{cm:UninstallProgram,JORDI All-in-One Toolbox}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\JORDI Toolbox"; Filename: "{app}\JORDI_Toolbox_GUI.exe"; WorkingDir: "{app}"; IconFilename: "{app}\JORDI_Toolbox_GUI.exe"; IconIndex: 0; AppUserModelID: "JordiSiKasepSoleh.JordiToolbox.3.0"; Tasks: desktopicon

[Run]
Filename: "{app}\JORDI_Toolbox_GUI.exe"; Description: "{cm:LaunchProgram,JORDI All-in-One Toolbox}"; Flags: nowait postinstall skipifsilent
