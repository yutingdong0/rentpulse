# Changelog

## Unreleased

## 0.1.0-beta.1

- Show one-bedroom plan summaries by community and place official listing links
  beside apartment numbers.
- Verify unit results when the displayed plan signal changes and observe result
  tabs without periodically reloading them.

- Check the rendered result page when its initial response has missing rents.
  Keep the last observed rent while the same unit is still listed.
- Record result-page loading and parsing errors separately from local receiver
  failures, including the HTTP status when available.

- Monitor all observed OurDomain floor plans, including studios. Follow an
  availability prompt with a check of the matching result page, and include
  official result links in unit alerts.
- Record plan changes, verification failures and comparable unit observations
  in an Amsterdam-time history on the local status page.

- Show per-plan last successful checks, retry countdowns and interrupted
  monitoring when the last reporting tab closes or observations become stale.

- Show observed one-bedroom unit details and official result links on the
  local browser status page.

- Mark sites stale on the local status page after six minutes without a
  successful observation and keep displaying the last verified inventory.

- Added a macOS user LaunchAgent configuration for login startup and automatic
  recovery of the local receiver.

- Alert once when a previously seen unit reappears after two spaced misses in
  comparable result pages.

- Show the latest validated observation per floor plan on the local status
  page, including previously alerted units absent from the latest results.

- Check both South East one-bedroom plans on each refresh, including the
  unselected panel.

- Added two-minute reloads for supported open rental tabs and a 15-minute
  cooldown for detected access challenges, without changing inventory on failure.

- Added a passive Chrome observer, a loopback receiver, persistent delivery
  keys and macOS or Telegram notifications for displayed one-bedroom results.

- Added offline OurDomain plan and unit parsers, apartment identity and
  one-bedroom filtering with synthetic fixtures and a Python CI workflow.

- Documented the initial scope, development workflow and OurDomain research plan.
- Recorded catalogue classifications and booking portal access restrictions.
