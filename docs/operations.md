# Run RentPulse on macOS

Start with the [local setup](../README.md#quick-start). For a Windows host, follow the [Windows deployment guide](windows.md).

## Start the receiver at login

The user LaunchAgent starts at login and restarts the receiver if it exits.
Chrome and the rental tabs still need to stay open. Sleep suspends browser
checks. Keep the checkout and its virtual environment at the same path.

After installing the Python environment, stop the foreground service with
Ctrl+C. From the project root, run these commands to install and start the
agent for your own account.

```sh
mkdir -p "$HOME/Library/LaunchAgents"
plist="$HOME/Library/LaunchAgents/local.rentpulse.receiver.plist"
.venv/bin/python scripts/render_launch_agent.py > "$plist"
plutil -lint "$plist"
launchctl bootstrap "gui/$(id -u)" "$plist"
```

Check [local status](http://127.0.0.1:8765/health). The service writes
`rentpulse-service.log` and `rentpulse-service-errors.log` in the project
directory. It uses the Telegram pairing saved by the wizard. Environment
variables set only in Terminal are unavailable to the LaunchAgent.
To load updated Python code, run
`launchctl kickstart -k "gui/$(id -u)/local.rentpulse.receiver"`.
To stop the agent and remove its automatic startup, first run
`launchctl bootout "gui/$(id -u)/local.rentpulse.receiver"`, then move
`local.rentpulse.receiver.plist` out of your Library's LaunchAgents folder.

## Back up and restore local state

From the project root, create a private SQLite snapshot while the receiver is
running. The snapshot contains observation history and delivery keys. Keep it
outside the repository and out of shared storage.

```sh
backup=$(mktemp /tmp/rentpulse-backup.XXXXXX)
sqlite3 -readonly rentpulse.sqlite3 ".backup '$backup'" &&
  sqlite3 -readonly "$backup" 'PRAGMA integrity_check;' &&
  printf 'Backup saved at %s\n' "$backup"
```

Keep the snapshot in a private persistent location after the integrity check
prints `ok`. To restore, set `backup` to that snapshot's absolute path and
stop the receiver. For an installed LaunchAgent, run
`launchctl bootout "gui/$(id -u)/local.rentpulse.receiver"`. For the foreground
receiver, press Ctrl+C. With the receiver stopped, preserve a snapshot of the
current database before restoring.

```sh
before_restore=$(mktemp /tmp/rentpulse-before-restore.XXXXXX)
sqlite3 -readonly rentpulse.sqlite3 ".backup '$before_restore'" &&
  sqlite3 rentpulse.sqlite3 ".restore '$backup'" &&
  sqlite3 -readonly rentpulse.sqlite3 'PRAGMA integrity_check;'
```

After the check prints `ok`, start the receiver and check `/health`. For the
LaunchAgent, use the same `launchctl bootstrap` command as during installation.
**Restoring an older snapshot can resend alerts first sent after that snapshot.**
Their delivery records may be absent from the restored database. Telegram
pairing is stored separately.

### Restore drill (2026-12-12)

The drill used a temporary database, synthetic listings and a simulated
notification sink. It left the live database and receiver untouched.

- The backup, pre-restore safety copy and restored database each returned
  `ok` from `PRAGMA integrity_check`.
- After reopening the restored database, both history records and the rendered
  history page matched the snapshot. Replaying the two listings already
  recorded as delivered in the backup produced zero alerts.
- A third listing first alerted after the backup. Restoring the older
  snapshot and replaying that listing produced one alert again.

## Configure Telegram manually

Set `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` together in the receiver's environment. For a LaunchAgent, use the [pairing wizard](../README.md#optional-telegram-notifications) to save the pairing locally.

## Update the beta

Restart the Python receiver after updating its code. In Chrome, reload the extension from `chrome://extensions`, then reload the supported rental tabs when their cooldowns allow it. Refresh the local dashboard to see updates.

Keep the SQLite database, pairing file, logs and backups private. The receiver accepts reports from local Chrome extension origins, so run it on a trusted computer.

## Collection history

Open **采集历史** in the status page to review up to seven days of successful
observations, rejected observations, access cooldowns and closed monitoring
tabs. Filter by property or move between pages. Times use Amsterdam local time.
Failed observations leave the last known inventory available on the overview.

If either property's recurring floor-plan list goes ten minutes without a
successful report, RentPulse sends an interruption alert through the configured
notification channel. It sends a recovery alert when the list reports again
and retries failed notification deliveries. Unit result reports do not reset
the floor-plan timer. The receiver and its host must be running to send alerts.
