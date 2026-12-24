# Repair the Windows integrity labels that can break the launcher and the game.
#
# If this project (or its parent folder) has a Low Mandatory Level label, then
# runtime\python\python.exe runs as Low integrity.  The game Java it starts then
# cannot write its %TEMP%\ModTheSpire\kotlin.jar cache, and DirectInput8Create
# fails with E_FAIL when the game window becomes active.
#
# Run this script as administrator (fix-permissions.cmd at the project root
# requests elevation and calls it).  It only raises the mandatory integrity
# label to Medium; it does not change ownership or ordinary permissions.

$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$workspace = Split-Path -Parent $project
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Error 'Administrator rights are required. Run fix-permissions.cmd as administrator.'
    exit 1
}

function Set-Medium([string]$path) {
    Write-Host "Setting Medium integrity: $path"
    & icacls.exe $path /setintegritylevel "(OI)(CI)M"
    if ($LASTEXITCODE -ne 0) {
        throw "icacls failed for $path (exit $LASTEXITCODE)"
    }
}

function Python-Is-Low {
    $lines = & icacls.exe (Join-Path $project 'runtime\python\python.exe') 2>&1
    return (($lines -join "`n") -match 'Low Mandatory Level')
}

Set-Medium $project
if (Python-Is-Low) {
    # The label comes from the folder above the project.  Changing an explicitly
    # inherited label on the project alone may not be enough, so also repair the
    # workspace folder whose low label was observed.
    Set-Medium $workspace
}
if (Python-Is-Low) {
    throw 'runtime\python\python.exe still has a Low integrity label.'
}

Write-Host ''
Write-Host 'Fixed: runtime\python\python.exe now has Medium integrity.'
& icacls.exe (Join-Path $project 'runtime\python\python.exe') | Select-String 'Mandatory Label'
Write-Host 'Close and reopen the launcher before starting the game.'
