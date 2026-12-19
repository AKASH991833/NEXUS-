# Fetch a pinned official Python runtime and build a portable x64 package.
$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$temp = Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString())
$stage = Join-Path $temp 'NEXUS'
$runtime = Join-Path $stage 'runtime'
$archive = Join-Path $temp 'python.zip'
$output = Join-Path $source 'NEXUS-Windows-x64.zip'
if (Test-Path $output) { throw "Move the existing $output before rebuilding." }
try {
    New-Item -ItemType Directory -Path $runtime -Force | Out-Null
    Invoke-WebRequest -UseBasicParsing -Uri 'https://www.python.org/ftp/python/3.13.12/python-3.13.12-embed-amd64.zip' -OutFile $archive
    if ((Get-FileHash $archive -Algorithm SHA256).Hash -ne '76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0') {
        throw 'Python archive checksum mismatch.'
    }
    Expand-Archive -LiteralPath $archive -DestinationPath $runtime
    Add-Content -LiteralPath (Join-Path $runtime 'python313._pth') -Value "`r`n.." -Encoding ASCII
    foreach ($name in @('Start.cmd','nexus.py','web','docs','qrcode','README.md')) {
        Copy-Item -LiteralPath (Join-Path $source $name) -Destination $stage -Recurse
    }
    Compress-Archive -Path $stage -DestinationPath $output
    Write-Host "Ready: $output"
} finally {
    if (Test-Path $temp) { Remove-Item -LiteralPath $temp -Recurse -Force }
}
