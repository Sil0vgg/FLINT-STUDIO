; FLINT installer script (Inno Setup 6). Built by build_windows.bat -> release\FLINTInstaller.exe
#define AppName "FLINT"
#define AppVersion "0.4.0"
#define AppPublisher "FLINT"
#define StudioExe "FLINTStudio.exe"

[Setup]
AppId={{B7C0E2A4-3F59-4E8B-9C21-6A1D5F0E7B42}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher={#AppPublisher}
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\FLINT
DefaultGroupName=FLINT
LicenseFile=..\LICENSE.txt
OutputDir=..\release
OutputBaseFilename=FLINTInstaller
SetupIconFile=..\flint\assets\flint.ico
UninstallDisplayIcon={app}\{#StudioExe}
WizardStyle=modern
WizardImageFile=wizard.bmp
WizardSmallImageFile=wizard_small.bmp
Compression=lzma2/ultra
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ChangesAssociations=yes
ChangesEnvironment=yes
CloseApplications=yes
RestartApplications=no
DisableProgramGroupPage=yes

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Create a &desktop shortcut"; GroupDescription: "Shortcuts:"; Flags: unchecked
Name: "addtopath"; Description: "Add FLINT to &PATH (lets you type ""flint"" in any terminal)"; GroupDescription: "Command line:"
Name: "assoc"; Description: "Open &.FLINT files with FLINT Studio (and give them the FLINT icon)"; GroupDescription: "File types:"

[Files]
Source: "..\release\FLINTStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\flint\assets\flint.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\flint\assets\flint-file.ico"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\examples\*"; DestDir: "{app}\examples"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\docs\*"; DestDir: "{app}\docs"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{autoprograms}\FLINT\FLINT Studio"; Filename: "{app}\{#StudioExe}"; IconFilename: "{app}\flint.ico"
Name: "{autoprograms}\FLINT\FLINT Documentation"; Filename: "{app}\docs"
Name: "{autoprograms}\FLINT\FLINT Examples"; Filename: "{app}\examples"
Name: "{autoprograms}\FLINT\Uninstall FLINT"; Filename: "{uninstallexe}"
Name: "{autodesktop}\FLINT Studio"; Filename: "{app}\{#StudioExe}"; IconFilename: "{app}\flint.ico"; Tasks: desktopicon

[Registry]
; ---- .FLINT file association + icon (HKA = this user, or all users for an admin install)
Root: HKA; Subkey: "Software\Classes\.FLINT"; ValueType: string; ValueData: "FLINT.Source"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source"; ValueType: string; ValueData: "FLINT Source File"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\DefaultIcon"; ValueType: string; ValueData: "{app}\flint-file.ico"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\shell\open"; ValueType: string; ValueName: "FriendlyAppName"; ValueData: "FLINT Studio"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\shell\open\command"; ValueType: string; ValueData: """{app}\{#StudioExe}"" ""%1"""; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\shell\run"; ValueType: string; ValueData: "Run with FLINT"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\shell\run"; ValueType: string; ValueName: "Icon"; ValueData: "{app}\flint.ico"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\FLINT.Source\shell\run\command"; ValueType: string; ValueData: "cmd.exe /k """"{app}\flint.exe"" run ""%1"""""; Tasks: assoc
; ---- PATH (system PATH for all-users installs, user PATH otherwise)
Root: HKLM; Subkey: "SYSTEM\CurrentControlSet\Control\Session Manager\Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: AdminAndNeedsPath; Tasks: addtopath
Root: HKCU; Subkey: "Environment"; ValueType: expandsz; ValueName: "Path"; ValueData: "{olddata};{app}"; Check: UserAndNeedsPath; Tasks: addtopath

[Run]
Filename: "{app}\{#StudioExe}"; Description: "Launch FLINT Studio"; Flags: nowait postinstall skipifsilent

[Code]
function EnvRoot(): Integer;
begin
  if IsAdminInstallMode then Result := HKEY_LOCAL_MACHINE else Result := HKEY_CURRENT_USER;
end;

function EnvKey(): String;
begin
  if IsAdminInstallMode then
    Result := 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
  else
    Result := 'Environment';
end;

function NeedsAddPath(): Boolean;
var
  OrigPath: String;
begin
  if not RegQueryStringValue(EnvRoot(), EnvKey(), 'Path', OrigPath) then
  begin
    Result := True;
    Exit;
  end;
  Result := Pos(';' + Uppercase(ExpandConstant('{app}')) + ';', ';' + Uppercase(OrigPath) + ';') = 0;
end;

function AdminAndNeedsPath(): Boolean;
begin
  Result := IsAdminInstallMode and NeedsAddPath();
end;

function UserAndNeedsPath(): Boolean;
begin
  Result := (not IsAdminInstallMode) and NeedsAddPath();
end;

procedure RemoveFromPath();
var
  P, Dir: String;
begin
  Dir := ExpandConstant('{app}');
  if not RegQueryStringValue(EnvRoot(), EnvKey(), 'Path', P) then Exit;
  StringChangeEx(P, ';' + Dir, '', True);
  StringChangeEx(P, Dir + ';', '', True);
  RegWriteExpandStringValue(EnvRoot(), EnvKey(), 'Path', P);
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then RemoveFromPath();
end;
