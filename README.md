# CB6 // LOCAL LEGISLATION TRACKER

A small, private, terminal-style tracker for legislation introduced by elected officials representing **Forest Hills and Rego Park**.

## Product goal

At a glance, answer three questions:

1. **What is active?** Bills and resolutions sponsored or co-sponsored by the area's elected representatives that have not reached a terminal outcome.
2. **What's new?** Newly introduced legislation, with the representative's role clearly identified as prime sponsor or co-sponsor.
3. **What's next?** The next scheduled hearing, committee meeting, stated meeting, vote, or other dated legislative action. Show "No date scheduled" when the official record has no confirmed date.

Keep the interface minimal. No policy essays, AI summaries, complex charts, or elaborate profiles are required.

## Initial scope: New York City Council

Track only Council districts whose official NYC Council directory lists Forest Hills and/or Rego Park. Current neighborhood-level discovery roster:

- District 21 — Shanel Thomas-Henry (Rego Park)
- District 24 — James F. Gennaro (Forest Hills and Rego Park)
- District 29 — Lynn C. Schulman (Forest Hills and Rego Park)
- District 30 — Phil Wong (Rego Park)

Official source: https://council.nyc.gov/districts/

This is a neighborhood-level discovery roster, not a parcel-level boundary overlay. Use the Council's address lookup/current district GIS for exact address assignment. The roster is date-effective and must not be applied retroactively to prior terms.

### Historical coverage

The requested archive window is 2024–2026. NYC Legistar identifies separate sessions: 2024–2025 and 2026–2029. Historical 2024–2025 representatives must be independently verified before those records are labeled as local-representative matches. Do not apply the current 2026–2029 roster to earlier bills.

## Minimal daily dashboard

- **Active bills:** one row per bill, with bill number, short official title, current status, prime sponsor/co-sponsors, and next confirmed key date.
- **New this week:** newly introduced bills, clearly marking sponsor versus co-sponsor.
- **Upcoming actions:** next dated hearings, committee agendas, stated meetings, and votes, linked to official records.
- **Last updated:** timestamp of the last successful source refresh.

Default sort: next key date first for active items; newest introduction first for new items. Keep a bill visible only once even when multiple tracked representatives sponsor it.

## Data rules

- NYC Council Legistar is the authoritative source for Council matters, sponsors, histories, events, and roll-call votes: https://council.nyc.gov/legislation/api/
- Use official records and preserve direct links to each bill and event.
- Distinguish prime sponsor from co-sponsor.
- An upcoming date is shown only when confirmed by an official event/agenda or matter-history record. Never infer a date.
- Separate bill status from next scheduled action.
- Preserve records and source timestamps; do not treat a bill disappearing from a limited query as withdrawn.
- Daily refresh, with manual refresh available.
- Weekly email is a concise Friday digest; no per-bill alerts.
- Keep this repository private and keep API credentials in GitHub Actions secrets.

## Expansion path

After the NYC Council tracker is stable, add the New York State Assembly and Senate, then the U.S. House and Senate. Use the same minimal fields and date-effective district-representative rosters at each level.

## Important current implementation caveat

The existing 2024–2026 sponsor scan was built using an earlier provisional roster. It must be corrected before its 997-record result is treated as a valid Forest Hills/Rego Park inventory. The current roster above adds District 21 and removes District 32, and historical 2024–2025 coverage requires a separate roster. The 997 count is not a verified local total.

## Running the current workflows

Open the repository's **Actions** tab to run the existing workflows manually. The daily snapshot and session scan are collection/testing infrastructure; the minimal user-facing dashboard described above is the target product.
