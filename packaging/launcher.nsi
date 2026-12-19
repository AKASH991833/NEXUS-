Unicode true
RequestExecutionLevel user
SilentInstall silent
Name "NEXUS"
OutFile "out/NEXUS/NEXUS.exe"
Icon "../nexus.ico"
Section
  SetOutPath "$EXEDIR"
  Exec '"$EXEDIR\runtime\pythonw.exe" "$EXEDIR\desktop.py"'
  IfErrors 0 done
  MessageBox MB_ICONSTOP "NEXUS cannot find its runtime. Extract the entire ZIP first."
  done:
SectionEnd
