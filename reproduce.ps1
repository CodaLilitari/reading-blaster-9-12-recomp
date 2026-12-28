[CmdletBinding()]
param(
    [ValidateSet('reading')][string]$Target = 'reading',
    [Parameter(Mandatory)][string]$Image,
    [Parameter(Mandatory)][string]$PCRecomp,
    [string]$OutputRoot = (Join-Path $env:LOCALAPPDATA 'RaveResearch\runs'),
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'

. (Join-Path $PSScriptRoot 'tools\msvc-x86.ps1')
$run = Join-Path $OutputRoot ("{0}-{1}" -f $Target,([guid]::NewGuid().ToString('N').Substring(0,12)))
Write-Output "Run folder $run"
& $Python -B (Join-Path $PSScriptRoot 'tools\baseline.py') $Target $Image --pcrecomp $PCRecomp --out $run
if ($LASTEXITCODE -ne 0) { throw 'Translation failed.' }
& $Python -B (Join-Path $PSScriptRoot 'tools\compile.py') $run --pcrecomp $PCRecomp
if ($LASTEXITCODE -ne 0) { throw 'Object compilation failed.' }
& $Python -B (Join-Path $PSScriptRoot 'tools\verify.py') $run
if ($LASTEXITCODE -ne 0) { throw 'Baseline verification failed.' }
