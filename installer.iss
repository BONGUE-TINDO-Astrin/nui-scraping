; installer.iss - Script Inno Setup pour BELIFE NIU Automate
;
; Empaquette l'executable et le dossier de navigateurs generes par build.ps1
; (dist\NUI-Automate.exe + dist\browsers\) dans un installeur Windows classique
; avec raccourci menu Demarrer/bureau et desinstalleur.
;
; Prerequis : avoir execute build.ps1 au prealable (dist\ doit exister).
; Compilation : ouvrir ce fichier avec Inno Setup Compiler, ou en ligne de
; commande : iscc installer.iss
;
; IMPORTANT : l'AppId ci-dessous est un espace reserve. Generez-en un reel et
; UNIQUE via le menu Tools > Generate GUID d'Inno Setup, puis remplacez-le et
; ne le changez plus jamais : c'est cet identifiant qui permet a une nouvelle
; version d'installer par-dessus l'ancienne (mise a jour en place) au lieu de
; creer une installation parallele.

#define MyAppName "BELIFE NIU Automate"
#define MyAppVersion "1.2"
#define MyAppPublisher "BELIFE"
#define MyAppExeName "NUI-Automate.exe"

[Setup]
AppId={{B7E2E7B4-2E63-4C41-9F2B-7B1C6B6B8D4A}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
OutputDir=installer_output
OutputBaseFilename=NUI-Automate-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
DisableProgramGroupPage=yes
UninstallDisplayIcon={app}\{#MyAppExeName}

[Languages]
Name: "french"; MessagesFile: "compiler:Languages\French.isl"

[Files]
; L'exe compile par build.ps1
Source: "dist\{#MyAppExeName}"; DestDir: "{app}"; Flags: ignoreversion
; Le Chromium correspondant, genere dans la MEME passe de build (voir build.ps1)
Source: "dist\browsers\*"; DestDir: "{app}\browsers"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\Desinstaller {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Lancer {#MyAppName}"; Flags: nowait postinstall skipifsilent
