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
- Current-year Int and Res matters, with the configured current representative roster.
- The current roster is maintained in `config/cb6_council_roster.json`.
- The roster is a neighborhood-level discovery list, not an exact address-to-district geocoder.
- Historical 2024–2025 results are not included in current-term totals until historical representatives are verified.

## Data collection

The daily GitHub Action runs `update.py` against the official NYC Council Legistar API. It retrieves matters, their sponsor relationships, upcoming events, and event agenda items. A persistent sponsor cache avoids refetching sponsor records when the matter's last-modified timestamp has not changed.

- API documentation: https://council.nyc.gov/legislation/api/
- Legistar portal: https://legistar.council.nyc.gov/
- API base: https://webapi.legistar.com/v1/nyc

The API token must be stored as the GitHub Actions repository secret `NYC_LEGISTAR_TOKEN`. Never commit the token.

## Important interpretation rules

- The role of prime sponsor is determined from the first sponsor sequence across **all** sponsors on the matter; tracked local sponsors are not automatically treated as prime sponsors.
- A matter appears once, even if multiple tracked representatives sponsor it.
- A matter is active unless its official status indicates a terminal outcome (e.g. enacted, adopted, withdrawn, vetoed, or filed at end of session).
- The next action is shown only when an upcoming official Council event agenda item links to the matter. Otherwise show “No date scheduled.”
- “New this week” includes current-year introductions in the last seven days and newly detected local sponsorship changes.
- A refresh failure preserves the previous report rather than publishing an empty or partial result.
- Historical scans remain separate and are not the source of current-term local totals.

## Run it

Open **Actions → Legislative Tracker → Run workflow** for a manual data refresh. It also runs at 9:15 AM and 6:15 PM Eastern daily, plus Friday at noon for the printable two-week calendar.

The separate **CB6 Full Session Scan** is now manual-only historical research infrastructure; it is not required for the daily dashboard.

## Expansion path

After the NYC Council monitor is stable, add New York State Assembly/Senate and then U.S. House/Senate, each with its own date-effective district roster and official data source.
