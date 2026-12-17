# RentPulse

Get notified when RentPulse sees a rental availability change on **OurDomain Amsterdam South East** or **Amsterdam Diemen**.

RentPulse is a **local beta for macOS and Windows**. Its Chrome extension observes the rental tabs you keep open. A local dashboard shows the latest observations, monitoring status and links to check availability on the official site.

- **See what changed.** Review observed units and the history of plan and availability changes.
- **Get an alert.** Use macOS notifications or connect a Telegram bot.
- **Find one-bedroom plans quickly.** The dashboard highlights them. Alerts can cover other observed room types, including studios.

[Quick start](#quick-start) · [Reading the dashboard](#reading-the-dashboard) · [Beta limits](#beta-limits) · [Project docs](#project-docs)

## Quick start

You'll need **Chrome**, **Git** and **Python 3.11+**. Use the [Windows deployment guide](docs/windows.md) to set up Telegram and start monitoring at login. The quick start below is for macOS.

### 1. Start the local receiver

```sh
git clone https://github.com/yutingdong0/rentpulse.git
cd rentpulse
python3 -m venv .venv
.venv/bin/python -m pip install -e .
.venv/bin/python -m rentpulse
```

Leave this Terminal window open. On later runs, double-click `Start RentPulse.command` or run the last command from the project directory.

### 2. Load the Chrome extension

Open `chrome://extensions`, enable **Developer mode**, click **Load unpacked**, and select the repository's [`extension/`](extension/) directory. Pin RentPulse to see its status badge.

### 3. Open a rental tab and check the dashboard

Open either official floor-plan page in Chrome's desktop layout.

- [Amsterdam South East](https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/onlineleasing/shell-ourdomain-amsterdam-south-east/floorplans.aspx)
- [Amsterdam Diemen](https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen2/floorplans.aspx)

Open the [local dashboard](http://127.0.0.1:8765/). Refresh it to see the latest observations. A recent successful read confirms that the extension has reported data. Keep Chrome, the floor-plan tabs and the receiver running to continue monitoring.

## Notifications

macOS notifications are the default. To send a test, open a second Terminal window in the project directory and run:

```sh
.venv/bin/python -m rentpulse --test
```

If macOS asks for permission, allow notifications for Script Editor.

### Optional: Telegram notifications

Create a dedicated bot with [@BotFather](https://t.me/BotFather). Double-click `Connect Telegram.command` or run `.venv/bin/python -m rentpulse --connect-telegram`. Follow the private-chat pairing prompts. The wizard sends a test message and stores the pairing in the ignored local `secrets/telegram.json` file. Keep the bot token private.

## Reading the dashboard

The overview shows monitoring status and recently observed listings. Expand the floor-plan details for individual checks, or open **History** to filter changes by property. Times are shown in Amsterdam time.

| What you see | What it means |
| --- | --- |
| Availability check offered | The official site offers a result lookup. Check the linked result for specific units. |
| Last observed / interrupted | The record is historical. Check the official site for current availability. |
| Unknown availability or rent | RentPulse lacks a usable observation for that field. |
| Cooldown (`WAIT`) | The affected tab pauses for at least 15 minutes after an access restriction. Let the cooldown finish before reloading. |

If the badge shows `OFF`, check the local receiver and reload the rental tab once when it is outside a cooldown. `?` indicates an unsupported layout and `!` indicates a rejected observation or delivery failure.

## Beta limits

- Supported floor-plan tabs normally reload about every two minutes while Chrome and the computer are awake. Sleeping or closing Chrome interrupts checks.
- RentPulse checks unit results when the catalogue first offers availability or its displayed count or action changes. Unit changes can be missed when the catalogue signal stays the same. Diemen's live one-bedroom result coverage still needs verification.
- Failed or incomplete reads preserve the last observed inventory. A result link takes you to the official site, where you verify availability and apply yourself.
- Follow the site's access rules. RentPulse pauses on detected challenges and leaves applications and reservations to you.

## Project docs

- [macOS operations](docs/operations.md) for running at login, updating, and backing up SQLite.
- [Development](docs/development.md) for tests, parser examples, and alert rules.
- [Roadmap](docs/roadmap.md) and [changelog](CHANGELOG.md) for Beta status and changes.

[MIT License](LICENSE)
