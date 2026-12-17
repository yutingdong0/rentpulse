# OurDomain investigation

## Official starting points

| Property | Catalogue | Destination of availability buttons |
| --- | --- | --- |
| Amsterdam South East | [Types](https://www.thisisourdomain.nl/amsterdam-south-east/apartments-studios) | [Floor plans](https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/onlineleasing/shell-ourdomain-amsterdam-south-east/floorplans.aspx) |
| Amsterdam Diemen | [Types](https://www.thisisourdomain.nl/amsterdam-diemen/apartments-studios) | [Floor plans](https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen2/floorplans.aspx) |

## Method

1. Review robots directives and terms per host. Use limited public reads.
   Stop on restrictions, authentication prompts, challenges or throttling.
2. Compare catalogue labels with detail pages and their actual booking links.
   Inspect public HTML first, then ordinary browser requests if needed and allowed.
3. Trace property, plan and unit identifiers across views. Check whether a plan
   groups multiple units and whether a unit retains its ID across observations.
4. Compare explicit bedroom counts or verified labels with studios, Superior
   and Loft variants. Check furnishing separately. Leave conflicts unresolved.
5. Check date filters, pagination, waitlists, availability dates and link stability.
   Require a complete response and explicit empty evidence before clearing inventory.
6. Record date, source, method, minimal sanitized example, interpretation and open
   questions. Exclude session parameters, headers, raw captures and personal data.

## Decisions awaiting evidence

Can public HTTP enumerate all bookable units at both sites? Which field links
each unit to an exact bedroom count? Can an alert link survive a fresh session?
What distinguishes a confirmed withdrawal from a partial response? Decide how
to handle initial inventory and reappearances before notification work.

## Findings from 2026-12-11

### Access and source selection

Each public robots.txt returned HTTP 200 on a single direct GET. The wildcard
rules differed by host.

| Host and evidence | Wildcard rule | Role |
| --- | --- | --- |
| [OurDomain](https://www.thisisourdomain.nl/robots.txt) | Allow / | Marketing catalogue |
| [South East supplied](https://southeast-thisisourdomain.securerc.co.uk/robots.txt) | Disallow / | Original candidate |
| [South East linked](https://ourdomain-amsterdam-south-east-rentcafewebsiteuk.securerc.co.uk/robots.txt) | Disallow / | Host linked by the South East catalogue |
| [Diemen](https://thisisourdomain.securerc.co.uk/robots.txt) | Disallow / | Supplied and linked host |

The South East hostname differs from the original lead. No redirect or
equivalence was verified. The [website terms](https://www.thisisourdomain.nl/terms-and-conditions)
also limit access methods and redistribution. An allow directive alone does
not establish permission to poll or republish data.

We stopped at the portal robots files. No portal pages, internal requests
or booking actions were tested. Browser automation would face the same
restriction. No supported inventory feed was verified.

### Catalogue evidence

Read the two public catalogues above and followed the official
[Superior](https://www.thisisourdomain.nl/amsterdam-south-east-apartments/1-bedroom-superior)
and [Loft](https://www.thisisourdomain.nl/amsterdam-diemen-apartments/1-bedroom-loft)
detail links. The following normalized examples describe categories only.

| Property | One-bedroom candidates | Furnishing shown |
| --- | --- | --- |
| South East | Standard apartment, Superior | Both unfurnished |
| Diemen | Standard apartment | Furnished and unfurnished variants |
| Diemen | Loft | Unfurnished |

Diemen also lists Superior studios and South East lists a two-bedroom
Superior. A keyword match on Superior would give false positives. Include a
Loft when explicitly classified as one bedroom. Do not infer a closed bedroom
from the name. Keep future furnished variants eligible.

Both catalogue text extracts contain an availability callout and an empty
message together. The callouts relate to a South East two-bedroom type and
Diemen studios. Visibility and freshness are unknown. Neither extract proves
that any particular unit is available or that inventory is empty.

### Decision and next evidence

Keep both properties in an unknown inventory state. Do not start polling.
Ask the operator for an approved read-only feed or official alert channel,
permitted frequency and reuse conditions. Request examples for multiple units
on one plan, a studio, a one-bedroom unit and a complete empty result.

Before Phase 1, verify stable property and unit keys across snapshots,
the unit-to-plan relationship, explicit bedroom evidence, furnishing,
bookability versus waitlist, dates, pagination and session-free links.
Conflicting fields must yield an unknown classification. A failed or partial
read cannot establish a withdrawal or trigger a later reappearance.
If only category alerts exist, review the reduced coverage with the maintainer.

### Follow-up on entry points and alerts (2026-12-11)

Compared anchor text, host and path in the public catalogue HTML without
following portal links. Counts describe links in one snapshot, not apartments.

| Catalogue | Check Availability | Available Now | Shared path segment |
| --- | ---: | ---: | --- |
| South East | 9 | 1 | `shell-ourdomain-amsterdam-south-east` |
| Diemen | 6 | 1 | `ourdomain-amsterdam-diemen2` |

The South East destination matches the maintainer's link. A generic booking
link still uses the [other South East address](https://southeast-thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-south-east/floorplans.aspx).
All categories at each property share a destination path, so that path alone
cannot identify a unit or establish its bedroom count. Redirects, query
parameters and inventory equivalence remain unverified.

The [Diemen FAQ](https://www.thisisourdomain.nl/amsterdam-diemen/faq) offers
availability notifications through the [Diemen path without 2](https://thisisourdomain.securerc.co.uk/onlineleasing/ourdomain-amsterdam-diemen/floorplans.aspx).
The FAQ separately says the old waiting list is closed to new applicants.
No registration was attempted. Delivery channel, coverage of the other path,
unit details and repeat alerts remain unknown. No equivalent signup was found
in the [South East FAQ](https://www.thisisourdomain.nl/amsterdam-south-east/faq).

The [Dutch RentCafe API terms](https://resources.yardi.com/legal/rc-api-tou/netherlands/)
describe access under an agreement with Yardi. We found no public renter API
or approved polling interval for either property. Without confirmed
withdrawals, alerts alone cannot reliably
distinguish a duplicate notification from a new availability period.

### Browser observations (2026-12-11)

Inspected the two existing browser tabs at the maintainer's request. Opened
the South East Superior results once and stopped before booking. The other
observations came from already loaded views and may be stale. Both portals
describe rolling publication. Neither view establishes a safe polling interval.

| Property | Plan | Bed | Observed action |
| --- | --- | --- | --- |
| South East | 1 Bedroom | 1 | Fully booked |
| South East | 1 Bed Superior | 1 | Check availability, then two unit rows with booking buttons |
| Diemen | Apartment, unfurnished | 1 | Get notified |
| Diemen | Apartment, furnished | 1 | Get notified |
| Diemen | Loft, unfurnished | 1 | Get notified |

South East uses tabs. The selected Superior panel ID ended in 1114768.
The same value appeared in the floorPlans parameter of availableunits.aspx
and in the results table ID. Its heading confirmed one bedroom. Two distinct
unitrow identifiers appeared under that single plan, each with a separate
apartment number and base rent. No move-in date was shown in those rows.
One plan can therefore represent multiple units. Treat property plus row ID
as a candidate key pending repeated observations. A plan ID alone would
collapse two alerts into one. Booking link stability remains unknown.

Diemen shows a table. Two studio rows offered availability checks while all
three one-bedroom rows offered registration only. Match the Bed cell within
each row or selected panel, then verify the corresponding results heading
and individual rows. Never associate a neighbouring studio button with a
one-bedroom plan. Registration alone supplies no positive availability
evidence. Missing or conflicting results must preserve prior observations.

The maintainer registered for alerts and reported receiving none. The cause
is unknown. Exclude official alerts as a required input. An approved recurring
source and a positive Diemen one-bedroom example remain open research needs.

### Cross-browser comparison and negative control (2026-12-11)

Two already loaded South East results in Chrome and the in-app browser
agreed on property 187334, plan 1114768 and both apartment-to-row mappings.
The query parameter `t` differed. Exclude the full URL from identity.
This supports a candidate key of provider, property and unit row suffix.
Recheck it across a later rental cycle before assuming permanent stability.
The two views do not establish current availability.

On Diemen, the compact view stayed on the plan list after an availability
click. Chrome opened a furnished Superior Plus Studio under property 184283.
Plan 1106317 matched table divFPH_1106317, with one unitrow entry. The plan
list said Studio and the result heading explicitly reported zero bedrooms.
The unit had a booking button. Exclude it even though its plan's size range
overlaps the furnished one-bedroom range. Returning to the catalogue showed
registration only for all three target plans.

Use the following cases for offline tests with synthetic identifiers.

| Input | Expected observation |
| --- | --- |
| Same two one-bedroom units across two layouts with different query strings | Two distinct units, no new event on the second view |
| Studio with a booking action and zero bedrooms | Excluded |
| Availability click leaves the list unchanged, or the result plan differs | Unknown, preserve previous inventory |
| Registration button without unit evidence | No positive match, no inferred unit withdrawal |

Read columns by label. Diemen includes size, deposit, amenities and date
columns that were absent in the South East result. Its date cell contained
a status rather than a calendar date. Record the date as unknown in that case.
Use normal browser navigation for these observations only. The rendered
views cannot establish whether plain HTTP contains the same rows. No
scheduled access method has been verified.

### Scheduled source review (2026-12-12)

The three portal robots files listed above still disallow automated access
to all paths. The official [booking guide](https://www.thisisourdomain.nl/book-now)
describes the rental process. It does not publish an inventory feed.
The [Yardi interface program](https://www.yardi.com/en-gb/company/become-an-interface-partner/)
describes integration with RentCafe clients under a data exchange agreement.
Searches for both communities did not establish a public source covering
unit-level one-bedroom inventory at both sites. The operator may have an
approved option that is not publicly documented.

Before scheduling reads, obtain a permitted source and frequency. Check one
non-empty response and one confirmed empty response for each property. Verify
stable unit identity, bedroom count, listing links and whether the results
cover all relevant units. If coverage is partial, limit alerts to observed
matches and preserve prior inventory for unobserved units. Keep the existing
Chrome observer and Telegram delivery available during this investigation.

### Browser beta access restrictions (2026-12-12)

The local SQLite verification history recorded two interruptions, 57 seconds
apart. Times below are Europe/Amsterdam (CET).

| Time | Property | Plan |
| --- | --- | --- |
| 11:06:19 | South East | 1 Bed Superior |
| 11:07:16 | Diemen | Superior Studio 1-person max., furnished |

Both entries display “遇到访问限制，暂停核查”. The verifier uses this
message for HTTP 403, HTTP 429 or recognized challenge markup in the
results response or the price-rendering frame. History stores the same
message for all of these paths, so it cannot identify the signal, the
request stage or the provider's trigger. Timing alone cannot establish
a shared limit. These interruptions leave availability unverified.

The beta normally reloads each supported tab every two minutes. On the
plan list it makes a separate results request for each actionable plan,
including studios, and may load the same result again in a frame if rents
are missing. Deduplication is scoped to the current document, so a reload
can repeat the checks. Several tabs can also add load because cooldown is
per tab. These are possible contributors to request volume.

On detection the verification loop stops for the affected tab. Keep it
paused for at least 15 minutes before a normal reload. A repeated restriction
starts a new cooldown. Do not refresh manually during the wait.

If automated checks are approved, the smallest change to consider is
verifying only explicitly identified target plans. That would remove the
Diemen studio request from a one-bedroom monitor, with narrower coverage
as the trade-off. Also consider leaving rent unknown when the initial
response omits it, which avoids the extra frame load but yields fewer
confirmed prices. A future local diagnostic could record the signal
(403, 429 or challenge markup) and stage without storing URLs or response
bodies. This incident does not establish a safe polling interval.

#### Recurrences on 2026-12-12

The local history recorded two further pairs on the same plans. Times are
Europe/Amsterdam (CET).

| South East · 1 Bed Superior | Diemen · furnished Superior Studio | Time between records |
| --- | --- | --- |
| 11:29:23 | 11:30:17 | 54 seconds |
| 15:01:03 | 15:01:00 | 3 seconds |

Diemen recorded a successful unit observation at 11:21:43 between its first
two interruptions. The later restriction therefore recurred after a successful
read. A separate South East network or timeout failure used a different
error path.

All three pairs involve the same plans and fall within one minute of each
other. This supports investigating overlapping verification activity,
including multiple tabs and the optional rent-rendering load. The history
provides neither the number and timing of preceding requests nor the
restriction signal and stage. It cannot establish a shared threshold across
the two hosts, a Mac wake-related cause, or a safe polling interval.
The preferred next evidence is a local record of the signal and stage on
the next naturally occurring failure. Keep the existing cooldown and
preserve the last successful inventory. This follow-up used local records
only.

Maintainer follow-up: the error page showed Cloudflare 1015 (“You are being
rate limited”). [Cloudflare's error reference](https://developers.cloudflare.com/support/troubleshooting/http-status-codes/cloudflare-1xxx-errors/)
maps this code to HTTP 429. This confirms rate limiting for the reported
page. The report did not specify which host, request stage or history
entry displayed the code. The site's counting window, threshold and block
duration remain unknown.

### Draft inquiry (unsent)

Send to the leasing contacts listed for
[South East](https://www.thisisourdomain.nl/amsterdam-south-east/contact)
and [Diemen](https://www.thisisourdomain.nl/amsterdam-diemen/contact).

Subject: Approved way to check one-bedroom availability

> Hello OurDomain team,
>
> I am looking for a one-bedroom home at Amsterdam South East or Diemen.
> Do you offer a read-only feed, an approved listing partner or another
> way to check availability automatically for personal notifications?
> I will apply manually.
>
> If a source is available, could you share which properties it covers,
> how often I may check it and whether it includes unit references,
> bedroom count and booking links? I would also appreciate confirmation
> that I can publish the code without publishing inventory or credentials.
> Thank you.
