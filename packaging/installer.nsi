Unicode true
RequestExecutionLevel user
Name "NEXUS Desktop"
OutFile "out/NEXUS-Setup.exe"
SetCompressor /SOLID lzma
Icon "../nexus.ico"
UninstallIcon "../nexus.ico"
InstallDir "$LOCALAPPDATA\Programs\NEXUS"
!include "MUI2.nsh"
!define MUI_ABORTWARNING
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\NEXUS.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
Section
  SetOutPath "$INSTDIR"
  File /r "out/NEXUS/*"
  WriteUninstaller "$INSTDIR\Uninstall.exe"
  CreateShortcut "$DESKTOP\NEXUS.lnk" "$INSTDIR\NEXUS.exe"
  CreateShortcut "$SMPROGRAMS\NEXUS.lnk" "$INSTDIR\NEXUS.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUS" "DisplayName" "NEXUS Desktop"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUS" "DisplayIcon" "$INSTDIR\NEXUS.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUS" "UninstallString" '"$INSTDIR\Uninstall.exe"'
SectionEnd
Section "Uninstall"
  Delete "$DESKTOP\NEXUS.lnk"
  Delete "$SMPROGRAMS\NEXUS.lnk"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\NEXUS"
  !include "out/remove.nsh"
  Delete "$INSTDIR\Uninstall.exe"
  RMDir "$INSTDIR"
SectionEnd
