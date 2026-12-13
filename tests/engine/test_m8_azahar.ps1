param(
    [Parameter(Mandatory)][string]$RunDirectory,
    [Parameter(Mandatory)][string]$Executable,
    [Parameter(Mandatory)][string]$Core,
    [Parameter(Mandatory)][string]$Data,
    [switch]$Interpreter,
    [switch]$ResetExit
)
$ErrorActionPreference = 'Stop'
$exePath = (Resolve-Path -LiteralPath $Executable).Path
$corePath = (Resolve-Path -LiteralPath $Core).Path
$dataPath = (Resolve-Path -LiteralPath $Data).Path
$root = (New-Item -Path $RunDirectory -ItemType Directory).FullName
$sd = New-Item -Path (Join-Path $root 'Azahar/sdmc/3ds/cvstodia-m8') -ItemType Directory -Force
foreach ($name in 'zone.txt','rooms','player.cvan','player.t3x','enemy.cvan','enemy.t3x') {
    Copy-Item -LiteralPath (Join-Path $dataPath $name) -Destination $sd.FullName -Recurse
}
[IO.File]::WriteAllText((Join-Path $sd.FullName 'm8-trace.on'), '')
Set-Location -LiteralPath $root
[Environment]::CurrentDirectory = $root
$source = (Get-Content -LiteralPath (Join-Path $PSScriptRoot 'm8_azahar_frontend.cs') -Raw).Replace('__CORE__', $corePath)
Add-Type -TypeDefinition $source
$flat = (Get-Content -LiteralPath (Join-Path $dataPath 'zone.txt') -Raw).Contains('entry atrio este 232 ')
[M8Probe]::Run($root, $exePath, $flat, $Interpreter.IsPresent, $ResetExit.IsPresent)
