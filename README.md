# Forest Hills / Rego Park Legislative Monitor

### [📱 Open the mobile dashboard](DASHBOARD.md)

### [🖨️ Two-week printable legislative calendar](WEEKLY_CALENDAR.md)

Every Friday at noon Eastern Time, the tracker performs an additional fresh scan and publishes a printable briefing for the following two Monday–Friday workweeks. Weekends are excluded. Manual refreshes also regenerate the briefing. The regular morning and evening scans continue updating the main dashboard; the printable briefing remains a Friday snapshot between manual refreshes.

Open **DASHBOARD.md** in the GitHub iPhone app. This private dashboard shows active legislation, new sponsorships and confirmed upcoming agenda dates. It regenerates after a successful daily or manual workflow run.


A private, minimal daily monitor of NYC Council legislation sponsored or co-sponsored by Council Members whose districts include Forest Hills and/or Rego Park.

## The daily view

1. **Active legislation** — bill/resolution number, official title, current status, local sponsors and roles, next confirmed Council action.
2. **New this week** — newly introduced matters and matters with a newly detected local sponsorship.
3. **Upcoming actions** — confirmed future Council events where a tracked matter appears on the agenda.
4. **Last updated** — timestamp of the last successful refresh.

No AI summaries, subject taxonomy, elaborate statistics, or per-bill alerts in this version.

## Current scope

- NYC Council only.
- Current-session (2026–2029) Int and Res matters, with the configured current representative roster.
- The current roster is maintained in `config/cb6_council_roster.json`.
- The roster is a neighborhood-level discovery list, not an exact address-to-district geocoder.
- Historical 2024–2025 results are not included in current-term totals until historical representatives are verified.

## Data collection

The daily GitHub Action runs `update.py` against the official NYC Council Legistar API. It retrieves matters, their sponsor relationships, upcoming events, and event agenda items. A persistent sponsor cache avoids refetching sponsor records when the matter's last-modified timestamp has not changed.

- API documentation: https://council.nyc.gov/legislation/api/
- Legistar portal: https://legistar.council.nyc.gov/
- API base: https://webapi.legistar.com/v1/nyc

The API token must be stored as the GitHub Actions repository secret `NYC_LEGISTAR_TOKEN`. Never commit the token.

## Data architecture

1. Collection: `update.py` fetches authoritative Legistar data by introduction year within the verified legislative session; it stops safely if the session configuration expires.
2. Storage: `output/live_previous_snapshot.json` is the canonical normalized inventory and comparison baseline. The sponsor cache is an API performance aid. `output/daily_report.json` is a generated report. `output/change_history.json` is an append-only, de-duplicated change archive seeded from the available prior report; the daily report displays a rolling 30-day window.
3. Presentation: `integration/latest.json` retains its existing complete UTS 1.0.0 contract. The additive `integration/dashboard.json` projection retains UTS health, metrics, events, and changes, plus complete new-bill and upcoming-action arrays; it omits the full active inventory and rolling history. This projection is version 1; older clients can continue using the complete feed. Both are validated before publication. The full report and calendar remain accessible unchanged.

The personal dashboard may use the compact feed and fall back to the complete UTS feed. The 2026–2029 session is verified in the January 7, 2026 Charter Meeting City Record (linked from the roster). Future sessions and changes to the representative roster require verification before configuration changes.

## Important interpretation rules

- The role of prime sponsor is determined from the first sponsor sequence across **all** sponsors on the matter; tracked local sponsors are not automatically treated as prime sponsors.
- A matter appears once, even if multiple tracked representatives sponsor it.
- A matter is active unless its official status indicates a terminal outcome (e.g. enacted, adopted, withdrawn, vetoed, or filed at end of session).
- The next action is shown only when an upcoming official Council event agenda item links to the matter. Otherwise show “No date scheduled.”
- “New this week” includes current-session introductions in the last seven days and newly detected local sponsorship changes.
- A refresh failure preserves the previous report rather than publishing an empty or partial result.
- Historical scans remain separate and are not the source of current-term local totals.

## Run it

Open **Actions → Legislative Tracker → Run workflow** for a manual data refresh. It also runs at 9:15 AM and 6:15 PM Eastern daily, plus Friday at noon for the printable two-week calendar.

The separate **CB6 Full Session Scan** is now manual-only historical research infrastructure; it is not required for the daily dashboard.

## Expansion path

After the NYC Council monitor is stable, add New York State Assembly/Senate and then U.S. House/Senate, each with its own date-effective district roster and official data source.
