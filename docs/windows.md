# Run RentPulse on Windows

Use a Windows account that stays signed in, with sleep disabled and an active
network connection. The desktop can stay locked. The receiver and the Chrome
extension both run in this account. Install Git, Google Chrome and Python 3.11
or newer, and make Python available as `python` in Windows PowerShell. Use a
checkout in your user's home directory and keep it at the same path.

## Install and pair Telegram

From Windows PowerShell under the account that will run RentPulse:

```powershell
git clone https://github.com/yutingdong0/rentpulse.git
Set-Location rentpulse
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-windows.ps1
.\.venv\Scripts\python.exe -m rentpulse --connect-telegram
```

If needed, supply the full path to Python with `-Python`. The installation
creates a local virtual environment and installs the Amsterdam time-zone data.
The pairing wizard takes a BotFather token at a hidden prompt and sends a
Telegram test message. Verify it appears on your phone. The pairing file
`secrets/telegram.json`, the SQLite database and service logs belong in the
local checkout. Keep them private and outside Git.

For a foreground check, run
`powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start-windows.ps1`
and open [the local dashboard](http://127.0.0.1:8765/). Stop the foreground
receiver with Ctrl+C before starting the scheduled receiver.

## Restore monitoring at login

From the same checkout and Windows account, run:

```powershell
powershell -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\install-windows.ps1 -RegisterStartup
$chrome = Get-ScheduledTask -TaskName 'RentPulse Chrome'
$profilePath = Join-Path $env:LOCALAPPDATA 'RentPulse\Chrome'
Start-Process -FilePath $chrome.Actions[0].Execute -ArgumentList ('--user-data-dir="{0}" about:blank' -f $profilePath)
```

In this separate Chrome profile, open `chrome://extensions`, enable
**Developer mode**, click **Load unpacked** and select the checkout's
`extension` directory. Do this once, before opening the rental tabs. Then
start the receiver and the task that opens both official floor-plan tabs:

```powershell
Start-ScheduledTask -TaskName 'RentPulse Receiver'
Start-ScheduledTask -TaskName 'RentPulse Chrome'
```

If a browser tab shows a cooldown, let it finish before refreshing or
manually starting the Chrome task again.

Both tasks run 15 minutes after the account signs in so a restarted browser
does not cut short a previous cooldown. The tasks have no execution time
limit. Task Scheduler retries the receiver up to three times at one-minute
intervals if it exits with an error. The receiver writes
`rentpulse-service.log` and `rentpulse-service-errors.log` in the checkout
and replaces them on the next launch. If Chrome is closed while signed in,
reopen it with the Chrome task after any pending cooldown. If Chrome is
installed elsewhere, pass its executable path to the installer with
`-Chrome`.

## Verify on the Windows host

1. Open [the dashboard](http://127.0.0.1:8765/) and then **采集历史**. Confirm that
   both Diemen and South East record current, successful floor-plan
   observations. If a site is in cooldown, wait for the full retry interval.
2. Run `.\.venv\Scripts\python.exe -m rentpulse --test` from the checkout
   and confirm the test notification on your phone.
3. Restart Windows and sign in to the same account. After the 15-minute
   login delay and a normal two-minute check cycle, confirm both Chrome tabs
   reopened in the dedicated profile and both properties have new successful
   observations. A locked desktop should continue to collect while awake.
4. To check outage notifications, close one floor-plan tab for at least ten
   minutes and verify one interruption message. Reopen it once any access
   cooldown has elapsed, then verify the recovery message.

## Update or stop

Stop the receiver task before updating. In the checkout run `git pull --ff-only`,
then rerun the installer to refresh dependencies. Start the receiver task
again, reload RentPulse at `chrome://extensions` in the dedicated profile,
and refresh the rental tabs when their cooldowns permit.

Use `Stop-ScheduledTask -TaskName 'RentPulse Receiver'` to stop the receiver,
and close the dedicated Chrome window to stop browser collection.
Disable both RentPulse tasks in Task Scheduler to stop login startup.
Windows logout, system shutdown and loss of power stop collection.
