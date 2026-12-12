# Develop RentPulse

## Run the checks

Use Python 3.11 or newer and Node.js 22 for the test suite. Run these commands from the repository root.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[dev]'
ruff check .
ruff format --check .
python -m pytest -q
node --test tests/extension/*.test.cjs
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

## Observation and alert rules

- The extension sends selected page markup to the local receiver. It stores the most recent catalogue signal in Chrome across reloads, tabs and browser restarts.
- A catalogue signal can prompt one sequential result check. A failed check is recorded as unverified. Missing rent stays unknown. A manually opened results tab can report rows without automatically reloading.
- SQLite stores observations and notification deduplication keys. Initial observations can alert immediately. An explicit `Fully Booked` panel resets its plan.
- A returning unit can alert after two comparable results missed it at least 90 seconds apart and within 15 minutes. Filtered results, unrecognized query parameters, failed reads and registration-only states do not qualify as misses.
- A result change is evidence about the observed rows. Confirmation of an empty inventory requires a verified empty layout. Delivery retries may repeat an alert if the process exits between sending and recording success.
