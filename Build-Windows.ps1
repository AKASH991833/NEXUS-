$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
$compiler = Get-Command makensis.exe -ErrorAction SilentlyContinue
if ($compiler) { $env:MAKENSIS = $compiler.Source }
elseif (Test-Path "${env:ProgramFiles(x86)}\NSIS\makensis.exe") {
    $env:MAKENSIS = "${env:ProgramFiles(x86)}\NSIS\makensis.exe"
}
if (!$env:MAKENSIS) { throw "Install NSIS 3 before building." }
python packaging/build.py
if ($LASTEXITCODE -ne 0) { throw "Packaging failed. Read the first error above." }
