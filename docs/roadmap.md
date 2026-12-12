# Roadmap

Each phase needs maintainer review before the next begins.

| Phase | Evidence of completion |
| --- | --- |
| 0 · Research | Verify access conditions, unit identity, bedroom classification and inventory semantics for both properties with sanitized examples. Record unresolved blockers. |
| 1A · Offline parsing | Parse synthetic plan and unit examples for both properties. Test exact bedroom filtering, identity and failures. Configure CI. |
| 1B · Local browser observations | Observe both properties in open Chrome tabs and save validated observations in SQLite. Verify that only complete, comparable results can establish that a unit is absent. |
| 2 · Alerts | Telegram delivers details and booking links. Tests cover first run, duplicates, returns, retries and recovery from incomplete checks. |
| 2A · Local beta overview redesign | An overview redesign and history pagination are implemented. Acceptance remains open. See below. |
| 3 · Operations | Improve local beta health reporting, backups and tested recovery. Revisit Docker if there is a deployment need. |
| 4 · Providers | A second provider demonstrates which interfaces can be shared. |
| 5 · Optional features | Evaluate additional dashboard features and subscriptions against user needs; the local beta overview is covered by phase 2A. |

Python supports quick parser tests. SQLite keeps observations durable without
a database service. The current roadmap uses the local Chrome beta. A separate
automated availability source is outside the current roadmap. Continue to
respect site access rules and the browser beta's challenge cooldown.

## 2A · Local beta overview redesign

Goal: turn the current status report into a clear rental-monitoring panel.
The first screen should answer: which target homes have been observed, whether
their checks are current, and where to verify them on the official site.
This is a local beta usability goal, independent of Docker or a second provider.
It does not replace end-to-end verification of monitoring coverage and alerts.

### Smallest useful scope

- Redesign the overview page only, retaining the existing monitoring, parsing,
  storage, event detection and notification behavior and the history page.
- Use a compact monitoring summary, followed by target floor-plan cards grouped
  by South East and Diemen, then recently observed target units and recent changes.
- Prioritize verified one-bedroom targets. Put other observed floor plans in a
  secondary, collapsed section; do not imply that every observed unit is a match.
- Show availability, any known count, check freshness and a clear official-site
  button. Show the next check or retry only when supported by actual scheduler
  data; otherwise state that the time is unknown.
- Keep full history and technical details accessible without making them the
  main content. Use relative times with exact Amsterdam timestamps available.
- Establish consistent deep-green accents, warm neutral backgrounds, typography,
  spacing and status treatments. Use the supplied extension's compact hierarchy
  and RentSlam's public property-card presentation as design references, with an
  independently designed desktop layout. No FlatRadar reference or reuse.

Trade-off: cards improve scanning for a small set of targets but use more space
than tables. Keep detailed records in tables. Do not add photo acquisition, maps,
new subscriptions or a frontend framework for this redesign.

### Acceptance criteria

- The first screen clearly separates rental availability from monitoring health;
  a successful report alone must not suggest complete coverage of all targets.
- Target plans are distinguishable from studios, two-bedroom homes and unverified
  classifications. Missing observations are shown as unknown, never as zero stock.
- Current observations, stale records, loading, failures and 15-minute challenge
  cooldowns have clear text labels; color is not the only signal. Old inventory
  remains explicitly marked as last observed when current checks fail.
- A target unit's number, plan, community, known rent and official link are easy
  to scan. Unavailable fields are not invented, and observed units are not
  presented as guaranteed currently available.
- The page remains usable on desktop and narrow mobile widths, with keyboard
  navigation, visible focus and readable contrast.
- Review representative populated, empty, stale and blocked states visually;
  run relevant rendering/behavior tests and lint and record actual results.

### Acceptance review (2026-12-12)

- Commit `aa610dd` adds the overview redesign and paginated history. The overview
  has site-level monitoring cards and an observed-unit table. Verified targets
  sort first, but the first screen still lacks a separate target-plan summary.
- Local checks passed on Python 3.14: 41 Python tests, 10 extension tests, and
  Ruff lint and format checks. The two HTTP receiver tests ran with loopback
  socket access.
- Synthetic views show a listing with its rent, a waiting-for-observations
  state, stale inventory marked as last observed, and a cooldown with an
  earliest retry time. Desktop screenshots showed the expected labels.
  The narrow screenshot clipped the history navigation and the listings
  link column. Confirm actual mobile viewport behavior and keyboard access
  before signing off.
- Live target coverage and Telegram delivery checks remain open.

### Overview follow-up (2026-12-12)

- Community cards now show identified one-bedroom plans, their last observation
  and an official link. A community without an identified target shows unknown
  availability. The listings table puts the official link next to the unit number.
- Headless Chrome verified populated, waiting, stale and cooldown views at
  390 and 1280 CSS pixels. The page stayed within the viewport, the History
  and listing links were visible, and the navigation links took visible
  keyboard focus. Wide tables can still scroll within their own regions.
- Current checks passed: 42 Python tests, 15 extension tests, Ruff lint and
  format checks, and `git diff --check`. The two live checks above remain open.

### Local beta live check (2026-12-12)

- At 15:42 CET, the receiver reported fresh catalogue observations for both
  South East one-bedroom plans and all three Diemen one-bedroom plans recorded
  in the research notes. South East showed one plan as fully booked and one as
  open for checking. All three Diemen plans offered registration.
- South East's last successful one-bedroom results read was at 15:32 CET.
  Its two observed units were historical at the time of this check. Diemen
  had no positive one-bedroom result to verify. Live unit-level coverage
  remains open. This review used local records without requesting portal pages.
- Telegram accepted one maintainer-authorized test notification sent to the
  configured private chat, and the maintainer confirmed receipt. A live listing
  event was outside this delivery test.

### First beta prerelease

The [v0.1.0-beta.1 milestone](https://github.com/yutingdong0/rentpulse/milestone/1)
tracks [release acceptance](https://github.com/yutingdong0/rentpulse/issues/2)
and the [Diemen live-result check](https://github.com/yutingdong0/rentpulse/issues/3).
The Diemen check remains a documented limitation of the prerelease.
