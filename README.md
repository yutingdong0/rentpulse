# RentPulse

RentPulse is a local beta rental availability monitor for the
Netherlands. The working name may change. The local prototype alerts on
changes displayed in open OurDomain tabs, reloading supported floor-plan tabs every two
minutes while Chrome is running.

## Local alerts on macOS

1. Install the Python environment below. Run `python -m rentpulse --test`
   to check notification delivery. Allow notifications for Script Editor
   if macOS asks. Run `python -m rentpulse` from the repository root or
   double-click `Start RentPulse.command`. Keep the process running.
2. In Chrome, open `chrome://extensions`, enable Developer mode, select
   Load unpacked and choose the [extension folder](extension). Pin RentPulse.
3. Open or reload the [South East](https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/onlineleasing/shell-ourdomain-amsterdam-south-east/floorplans.aspx)
   and [Diemen](https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen2/floorplans.aspx)
   tabs. Use desktop layout. RentPulse monitors all displayed room types,
   including studios, and checks unselected South East panels.
4. Visit [local status](http://127.0.0.1:8765/health) to check the last
   successful observation since startup. Refresh this page for updates.
   The overview separates monitoring state from the last observed listings.
   Expand the floor-plan details for per-plan status. The overview shows the
   latest five changes. Open History to filter by property and browse 20
   changes per page. Expand an event to see the previous comparable check
   when available. Both pages use Amsterdam time.
   Command-line clients can still request the plain-text health endpoint.
   Each floor plan shows its last successful check and monitoring state.
   An access challenge shows the scheduled retry. Closing the last reporting
   tab marks its scope interrupted. If no close event arrives, six minutes
   without a successful check marks the observation stale. A unit results tab
   does not keep its property's floor plan list current.
   This can happen when Chrome is asleep or a rental tab is in a cooldown.
   OK means received, OFF means disconnected, ? means no supported layout,
   and ! means a rejected observation or delivery failure. Reload a rental
   tab after restarting the service. Stop the foreground service with Ctrl+C.

By default alerts use macOS. For Telegram, create a dedicated bot with
[@BotFather](https://t.me/BotFather), then double-click
`Connect Telegram.command` or run `python -m rentpulse --connect-telegram`.
Paste the token at the hidden prompt and follow the private chat pairing
instructions. The wizard sends a test message and saves the pairing in
the ignored `secrets/telegram.json` file. Keep the token out of chat and Git.
Restart the service after upgrading from a version that predates the wizard.
You can also configure `TELEGRAM_BOT_TOKEN` and `TELEGRAM_CHAT_ID` together
in the service environment. Floor-plan alerts link to the property's plan page.
Alerts with a verified unit number link directly to the plan's result page.

The extension reads visible plan or unit tables on page load and DOM changes.
It sends selected markup to the loopback receiver. Supported floor-plan tabs reload
every two minutes. Close them to stop monitoring. Detected access challenges
or rate-limit pages show WAIT and delay the next reload by 15 minutes. Repeated
challenges start another cooldown; no challenge is solved or bypassed. Unknown
layouts and failed observations never count as empty inventory. Chrome and the
computer must remain running for checks; alarm timing may be delayed by sleep.
Reload this extension in chrome://extensions after upgrading, then reload the
rental tabs. It never books or applies. The receiver accepts Chrome extension origins on
this machine. Run it only on a trusted computer. SQLite stores delivery
keys in `rentpulse.sqlite3` in the working directory. Initial matches alert
immediately. A plan prompt reports that the official results can be checked.
The extension requests the matching official results once when a plan first
offers availability or when the displayed count or availability action changes.
It saves the last signal in Chrome across reloads, tabs and browser restarts.
A failed attempt is recorded as unverified. Missing rent is shown as unknown
without loading the result again. Previously observed units are retained when
the check fails. The extension sends requests sequentially and stops the
affected tab's checks during cooldown. It reads a manually opened result page
but does not auto-refresh it. Unit changes with the same list signal can go
undetected, especially when the availability button shows no count.
An explicit Fully Booked panel resets that plan. Two comparable results that miss a previously seen unit at least 90 seconds
apart (within 15 minutes) allow one “seen again” alert when that unit returns.
This describes a change in observed results. It does not confirm withdrawal.
Results with known filters or unrecognized query parameters, failed reads,
and registration-only states do not count as misses. Empty result layouts
need official evidence before RentPulse can report confirmed zero inventory.
A separately opened result tab can still report visible unit rows.
Delivery retries can duplicate an alert if the process stops after sending
but before recording success.

The local beta alerts on all floor plans shown at OurDomain Amsterdam South
East and Amsterdam Diemen. It uses explicit bedroom evidence and includes
furnished and unfurnished units. It applies no rent, floor, area or pet filters.

Each alert should identify the apartment and link to the official booking
page. A return to availability merits a new alert. Repeated sightings during
one availability period do not. Failed checks must preserve the last known
inventory. RentPulse will never apply for or reserve housing.

See the [roadmap](docs/roadmap.md) for scope and acceptance status. Diemen's
one-bedroom result coverage still needs verification on a live listing.

Licensed under the [MIT License](LICENSE).

## Run the receiver in the background on macOS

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

### Back up and restore local state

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
Restoring an older snapshot can cause alerts sent after the snapshot to be
sent again. Telegram pairing is stored separately and stays in place.

## Install and test

Use Python 3.11 or newer. From the repository root on macOS or Linux, run

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
python -m pytest -q
```

The tests use invented HTML examples based on browser observations.
Beautiful Soup reads the supplied markup without a browser or network calls.
The examples cover the observed layouts and hypothetical Diemen one-bedroom
results. They do not establish compatibility with live HTML or mobile layouts.

## Try a sample

```python
from pathlib import Path
from rentpulse.filters import is_one_bedroom
from rentpulse.ourdomain import Plan, parse_units

html = Path("tests/fixtures/south.html").read_text(encoding="utf-8")
url = "https://example.invalid/availableunits.aspx?myOlePropertyId=10&floorPlans=20"
units = parse_units(html, url, Plan(property_id="10", plan_id="20", bedrooms=1))
print([unit.number for unit in units if is_one_bedroom(unit)])  # ['A', 'B']
```

Pass one selected panel to `parse_south_panel` or one desktop plan table to
`parse_diemen_table`. A check button only indicates that details can be
requested. Diemen's numeric plan ID comes from a recognized official
availability control on the same row. The extension records only the numeric
ID, and the receiver checks the result heading against the observed plan.

`parse_units` checks the supplied result URL, plan table, bedroom evidence
and booking actions. The URL is never fetched. Each returned apartment has
a candidate key scoped to its provider and property. Missing furnishing or
unrecognized rent remains unknown. A `ParseError` means the caller should
preserve prior observations. A successful parse covers only supplied rows.
Neither completeness nor a genuine empty inventory can yet be established.
