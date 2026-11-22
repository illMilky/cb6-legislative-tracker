# CB6 // LEGISLATIVE TRACKER

Internal, terminal-style legislative tracker for Queens Community District 6.

## Current status: NYC Council discovery stage

The GitHub Actions workflow runs `python update.py` daily at **14:00 UTC**
(9 AM EST / 10 AM EDT), or manually through **Actions → Legislative Tracker → Run workflow**.

The script requires the existing repository secret **`NYC_LEGISTAR_TOKEN`**.

Each successful run:
- Fetches the latest 100 introduced NYC Council matters from the official Legistar API.
- Reports how many sampled matters are introductions (`Int`) or resolutions (`Res`).
- Compares matching IDs with the previous successful sample and reports changes.
- Prints a compact terminal summary in the GitHub Actions log.
- Saves `output/daily_report.json` and `output/previous_snapshot.json` in this private repository.
- Attaches the daily JSON report to the workflow run.

**Important scope limitation:** These are *sample statistics*, **not CB6 legislative
statistics**. The latest 100 introduced matters are not the full current session.
A bill leaving the sample does not mean it was withdrawn. The first run establishes
a baseline and does not invent change counts. Sponsor filtering, CB6 representative
verification, full session ingestion, votes, confirmed upcoming actions, and weekly
email delivery remain to be implemented.

## Run it manually

1. Open the repository's **Actions** tab.
2. Select **Legislative Tracker**.
3. Choose **Run workflow** on `main`.
4. Open the completed run → **Refresh NYC Council snapshot** to view the summary.

## Security

Keep the repository private. Never put the Legistar token in source files, logs,
or exported JSON. Configure the token only under repository **Settings → Secrets
and variables → Actions** as `NYC_LEGISTAR_TOKEN`.

## Next implementation milestone

Confirm the current NYC Council representatives overlapping Queens CB6 using
official district boundaries, then collect all current-session legislation sponsored
or cosponsored by those verified representatives. Only then can this report be
labeled a CB6 legislative tracker rather than a discovery sample.
