param([switch]$Scheduled)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Install RentPulse first with scripts\install-windows.ps1.'
}

if ($Scheduled) {
    $receiver = Start-Process -FilePath $python -ArgumentList '-u', '-m', 'rentpulse' `
        -WorkingDirectory $root -NoNewWindow -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $root 'rentpulse-service.log') `
        -RedirectStandardError (Join-Path $root 'rentpulse-service-errors.log')
    exit $receiver.ExitCode
}

Push-Location -LiteralPath $root
try {
    & $python -u -m rentpulse
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
