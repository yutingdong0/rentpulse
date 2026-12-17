param(
    [string]$Python = 'python',
    [string]$Chrome = '',
    [switch]$RegisterStartup
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root '.venv'
$receiverPython = Join-Path $venv 'Scripts\python.exe'

Push-Location -LiteralPath $root
try {
    if (-not (Test-Path -LiteralPath $receiverPython -PathType Leaf)) {
        & $Python -c 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)'
        if ($LASTEXITCODE -ne 0) { throw 'RentPulse requires Python 3.11 or later.' }
        & $Python -m venv $venv
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the RentPulse virtual environment.' }
    }
    & $receiverPython -m pip install -e .
    if ($LASTEXITCODE -ne 0) { throw 'Could not install RentPulse.' }

    if (-not $RegisterStartup) {
        Write-Host 'Installed. Run .venv\Scripts\python.exe -m rentpulse --connect-telegram to pair Telegram.'
        return
    }

    & $receiverPython -c 'from rentpulse.alerts import notification_account; notification_account()'
    if ($LASTEXITCODE -ne 0) { throw 'Pair Telegram before registering the login tasks.' }

    if (-not $Chrome) {
        $Chrome = @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:LOCALAPPDATA) |
            Where-Object { $_ } |
            ForEach-Object { Join-Path $_ 'Google\Chrome\Application\chrome.exe' } |
            Where-Object { Test-Path -LiteralPath $_ -PathType Leaf } |
            Select-Object -First 1
    }
    if (-not $Chrome -or -not (Test-Path -LiteralPath $Chrome -PathType Leaf)) {
        throw 'Chrome was not found. Pass its executable path with -Chrome.'
    }
    $Chrome = (Resolve-Path -LiteralPath $Chrome).Path

    $user = [System.Security.Principal.WindowsIdentity]::GetCurrent().Name
    $principal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
    $trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
    # A previous browser session may have ended during a 15-minute cooldown.
    $trigger.Delay = 'PT15M'
    $settings = @{
        ExecutionTimeLimit = [TimeSpan]::Zero
        AllowStartIfOnBatteries = $true
        DontStopIfGoingOnBatteries = $true
        MultipleInstances = 'IgnoreNew'
    }
    $receiverSettings = New-ScheduledTaskSettingsSet @settings -RestartCount 3 `
        -RestartInterval (New-TimeSpan -Minutes 1)
    $chromeSettings = New-ScheduledTaskSettingsSet @settings

    $startScript = Join-Path $PSScriptRoot 'start-windows.ps1'
    $powershell = Join-Path ([Environment]::GetFolderPath('System')) 'WindowsPowerShell\v1.0\powershell.exe'
    $receiverAction = New-ScheduledTaskAction -Execute $powershell -WorkingDirectory $root `
        -Argument ('-NoProfile -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File "{0}" -Scheduled' -f $startScript)
    $profilePath = Join-Path $env:LOCALAPPDATA 'RentPulse\Chrome'
    $south = 'https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/onlineleasing/shell-ourdomain-amsterdam-south-east/floorplans.aspx'
    $diemen = 'https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen2/floorplans.aspx'
    $chromeAction = New-ScheduledTaskAction -Execute $Chrome -WorkingDirectory $root `
        -Argument ('--user-data-dir="{0}" --new-window "{1}" "{2}"' -f $profilePath, $south, $diemen)

    Register-ScheduledTask -TaskName 'RentPulse Receiver' -Action $receiverAction -Trigger $trigger `
        -Principal $principal -Settings $receiverSettings -Force | Out-Null
    Register-ScheduledTask -TaskName 'RentPulse Chrome' -Action $chromeAction -Trigger $trigger `
        -Principal $principal -Settings $chromeSettings -Force | Out-Null
    Write-Host 'Registered RentPulse Receiver and RentPulse Chrome for this Windows login.'
    Write-Host 'See docs\windows.md for first launch, loading the extension, and the reboot check.'
} finally {
    Pop-Location
}
