[CmdletBinding()]
param(
    [Parameter(Mandatory)][string]$Image,
    [Parameter(Mandatory)][string]$PCRecomp,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'RaveResearch\runs'),
    [string]$Python = 'python',
    [switch]$SmokeTest
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'tools\msvc-x86.ps1')

$run = Join-Path $OutputRoot ('reading-win32-' + [guid]::NewGuid().ToString('N').Substring(0,12))
Write-Output "Run folder $run"
& $Python -B -u (Join-Path $PSScriptRoot 'tools\reading.py') $Image --pcrecomp $PCRecomp --out $run
if ($LASTEXITCODE -ne 0) { throw 'Translation failed.' }

& $Python -B -u (Join-Path $PSScriptRoot 'tools\winbuild.py') $run --pcrecomp $PCRecomp
if ($LASTEXITCODE -ne 0) { throw 'Windows build failed.' }

if ($SmokeTest) {
    & $Python -B -u (Join-Path $PSScriptRoot 'tools\smoke.py') $run
    if ($LASTEXITCODE -ne 0) { throw 'Reading Blaster 9-12 smoke test failed.' }
}
Write-Output ("Ready to play  " + (Join-Path $run 'play\RaveReading.exe'))
