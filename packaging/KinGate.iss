; Test installer for the owner's own PCs (PRD F16). Not a release: see the release gates in PRD.md.
[Setup]
AppId={{D5EADB9B-1B97-41C6-97DF-F32F35918DE3}
AppName=KinGate (test build)
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\KinGate
DisableProgramGroupPage=yes
DisableDirPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=KinGate-Setup-test
Compression=lzma2
SolidCompression=yes
CloseApplications=yes

[Messages]
WelcomeLabel2=This is an UNFINISHED TEST VERSION of KinGate. Do not rely on it to protect a child.%n%nSetup downloads about 40 MB of face recognition files from GitHub.

[Tasks]
Name: "lockdown"; Description: "Turn off Incognito, Guest windows and new profiles in Chrome for everyone on this PC (recommended; asks for administrator permission)"

[Files]
Source: "..\build\dist\KinGate\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion
Source: "..\extension\*"; DestDir: "{app}\extension"; Excludes: "tests,README.md"; Flags: recursesubdirs ignoreversion
Source: "..\docs\release\1-privacy-notice.md"; DestDir: "{app}\docs\release"; Flags: ignoreversion
Source: "..\docs\release\4-known-limits.md"; DestDir: "{app}\docs\release"; Flags: ignoreversion
Source: "..\prototype\blocklists\*"; DestDir: "{app}\blocklists"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\KinGate Setup"; Filename: "{app}\KinGateSetup.exe"

[Registry]
; Written by the setup wizard; listed here only so that uninstalling removes them.
Root: HKCU; Subkey: "Software\Google\Chrome\NativeMessagingHosts\com.kingate.host"; Flags: dontcreatekey uninsdeletekey
Root: HKCU; Subkey: "Software\Microsoft\Edge\NativeMessagingHosts\com.kingate.host"; Flags: dontcreatekey uninsdeletekey

[Run]
Filename: "{app}\KinGateSetup.exe"; Parameters: "--fetch-models"; StatusMsg: "Downloading face recognition files..."
Filename: "{app}\KinGateSetup.exe"; Description: "Open KinGate Setup"; Flags: postinstall nowait skipifsilent

[Code]
const
  PolicyKey = 'SOFTWARE\Policies\Google\Chrome';
  MarkerKey = 'Software\KinGate';
  PolicyCount = 3;

// Returns the name of one of the Chrome settings KinGate turns off.
function PolicyName(Index: Integer): String;
begin
  case Index of
    0: Result := 'IncognitoModeAvailability';
    1: Result := 'BrowserGuestModeEnabled';
  else
    Result := 'BrowserAddPersonEnabled';
  end;
end;

// Returns the value that turns that setting off (Incognito uses 1 for "disabled", the others 0).
function PolicyOff(Index: Integer): Cardinal;
begin
  if Index = 0 then Result := 1 else Result := 0;
end;

// True if the setting is present and holds the "off" value.
function IsOff(Index: Integer): Boolean;
var
  Value: Cardinal;
begin
  Result := RegQueryDWordValue(HKLM64, PolicyKey, PolicyName(Index), Value) and (Value = PolicyOff(Index));
end;

// Runs registry commands with one administrator prompt; the caller checks the result in the registry.
procedure RunAsAdmin(Commands: String);
var
  Code: Integer;
begin
  ShellExec('runas', ExpandConstant('{sys}\cmd.exe'), '/c ' + Commands, ExpandConstant('{sys}'), SW_HIDE, ewWaitUntilTerminated, Code);
end;

// After installing, adds the settings that are not there yet (never changing existing ones) and notes which KinGate added.
procedure CurStepChanged(CurStep: TSetupStep);
var
  I: Integer;
  Commands: String;
  Wanted: array[0..2] of Boolean;
  Failed: Boolean;
begin
  if (CurStep <> ssPostInstall) or not WizardIsTaskSelected('lockdown') then
    exit;
  Commands := '';
  for I := 0 to PolicyCount - 1 do
  begin
    Wanted[I] := not RegValueExists(HKLM64, PolicyKey, PolicyName(I));
    if Wanted[I] then
    begin
      if Commands <> '' then Commands := Commands + ' & ';
      Commands := Commands + 'reg add HKLM\' + PolicyKey + ' /v ' + PolicyName(I) + ' /t REG_DWORD /d ' + IntToStr(PolicyOff(I)) + ' /f /reg:64';
    end;
  end;
  if Commands = '' then
    exit;
  RunAsAdmin(Commands);
  Failed := False;
  for I := 0 to PolicyCount - 1 do
    if Wanted[I] then
      if IsOff(I) then RegWriteDWordValue(HKCU, MarkerKey, PolicyName(I), 1) else Failed := True;
  if Failed then
    SuppressibleMsgBox('Chrome was not fully locked down: Incognito, Guest windows or new profiles may still be available.', mbInformation, MB_OK, IDOK);
end;

// On uninstall, removes only the settings KinGate added and that are unchanged.
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  I: Integer;
  Commands: String;
begin
  if CurUninstallStep <> usUninstall then
    exit;
  Commands := '';
  for I := 0 to PolicyCount - 1 do
    if RegValueExists(HKCU, MarkerKey, PolicyName(I)) and IsOff(I) then
    begin
      if Commands <> '' then Commands := Commands + ' & ';
      Commands := Commands + 'reg delete HKLM\' + PolicyKey + ' /v ' + PolicyName(I) + ' /f /reg:64';
    end;
  if Commands <> '' then
    RunAsAdmin(Commands);
  for I := 0 to PolicyCount - 1 do
    if RegValueExists(HKCU, MarkerKey, PolicyName(I)) and IsOff(I) then
    begin
      SuppressibleMsgBox('Chrome is still locked down, because administrator permission was not given.', mbInformation, MB_OK, IDOK);
      exit;
    end;
  RegDeleteKeyIncludingSubkeys(HKCU, MarkerKey);
end;

[UninstallDelete]
; Saved faces, PIN, settings, logs and downloaded files.
Type: filesandordirs; Name: "{localappdata}\KinGate"
