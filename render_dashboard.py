"""Render a compact, private GitHub Mobile-friendly Markdown legislative dashboard.

Runs only after update.py succeeds. Does not make API calls or change the data.
"""
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

REPORT = Path("output/daily_report.json")
TARGET = Path("DASHBOARD.md")


def clean(value):
    return " ".join(str(value or "").replace("|", "¦").replace("[", "(").replace("]", ")").split())


def day(value):
    if not value:
        return "Not scheduled"
    try:
        return dt.date.fromisoformat(str(value)[:10]).strftime("%b %d, %Y")
    except ValueError:
        return "Date unavailable"


def eastern_date(value):
    if not value:
        return "Unavailable"
    try:
        d = dt.datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=dt.timezone.utc)
        return d.astimezone(ZoneInfo("America/New_York")).strftime("%b %d, %Y")
    except (ValueError, TypeError):
        return "Unavailable"


def official_change_date(entry):
    # Introduction and agenda dates are not dates of later sponsorship/status changes.
    if entry.get("type") == "newly_tracked" and entry.get("introduced"):
        return "Official introduction: " + day(entry["introduced"])
    return "Official change date unavailable"


def sponsor_dates(s):
    label = clean(s.get("member")) + " (District " + clean(s.get("district")) + ", " + clean(s.get("role")) + ")"
    return label + "; official sponsorship date unavailable"


def local_roles(record):
    sponsors = record.get("sponsors") or []
    if not sponsors:
        return "Sponsorship unavailable"
    return "; ".join(
        sponsor_dates(s)
        for s in sponsors
    )


def bill_line(record):
    number = clean(record.get("number") or "Bill")
    title = clean(record.get("title") or "Title unavailable")
    url = record.get("url")
    head = f"[{number}]({url})" if isinstance(url, str) and url.startswith("https://") else number
    next_action = record.get("next_action")
    scheduled = day(next_action.get("date")) + " — " + clean(next_action.get("event")) if next_action else "Not scheduled"
    return (
        f"- **{head} — {title}**" + (" — NEW CHANGE" if record.get("changed_this_scan") else "") + "\n"
        f"  - Introduced: {day(record.get('introduced')) if record.get('introduced') else 'Unavailable'} · Status: {clean(record.get('status') or 'Status unavailable')}\n"
        f"  - Council member(s): {local_roles(record)}\n"
        + (f"  - Official passage: {day(record['passed'])}\n" if record.get("passed") else "")
        + (f"  - Official enactment: {day(record['enacted'])}\n" if record.get("enacted") else "")
        + 
        f"  - Next confirmed agenda item: {scheduled}"
    )


def render(report):
    stamp = report.get("generated_at_utc")
    try:
        updated = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        timestamp = updated.astimezone(ZoneInfo("America/New_York")).strftime("%b %d, %Y at %I:%M %p %Z")
    except (TypeError, ValueError, AttributeError):
        raise ValueError("Report missing a valid update timestamp")
    active = report.get("active")
    recent = report.get("new_this_week")
    upcoming = report.get("upcoming_actions")
    if not all(isinstance(x, list) for x in (active, recent, upcoming)):
        raise ValueError("Report is missing dashboard arrays")
    if report.get("active_count") != len(active) or report.get("new_this_week_count") != len(recent):
        raise ValueError("Report count mismatch; refusing to publish dashboard")

    change = report.get("change_summary") or {}
    state = change.get("state")
    if state == "changed":
        indicator = f"**CHANGED — {change.get('total', 0)} change(s) since previous scan**"
    elif state == "no_changes":
        indicator = "**NO CHANGES since previous scan**"
    else:
        indicator = "**CHANGE CHECK PENDING — comparison begins with next scan**"
    labels = {
        "newly_tracked": "Newly tracked", "no_longer_tracked": "No longer tracked",
        "status_changed": "Status changes", "sponsorship_changed": "Sponsorship changes",
        "agenda_added": "Agenda items added", "agenda_removed": "Future agenda items removed"
    }
    change_counts = [
        f"{label}: {change.get('counts', {}).get(key, 0)}"
        for key, label in labels.items() if change.get('counts', {}).get(key, 0)
    ]

    active_by_number = {x.get("number"): x for x in active}
    scheduled = [x for x in active if x.get("next_action")]
    scheduled.sort(key=lambda x: x["next_action"].get("date") or "")
    unscheduled = [x for x in active if not x.get("next_action")]
    unscheduled.sort(key=lambda x: x.get("introduced") or "", reverse=True)

    lines = [
        "# Forest Hills / Rego Park — Legislative Monitor",
        "",
        "**NYC Council · Internal daily snapshot**",
        "",
        f"**Last verified:** {timestamp}",
        "",
        indicator,
        "",
        *([", ".join(change_counts), ""] if change_counts else []),
        "",
        f"**Active:** {report['active_count']} · **New this week:** {report['new_this_week_count']} · **Upcoming agenda actions:** {report.get('upcoming_actions_count', 0)}",
        "",
        "> Counts are based on the current-year Council data and the configured neighborhood representative roster. An agenda date is not necessarily a hearing or vote; open the official record to confirm details.",
        "",
    ]
    lines.extend(["## Changes since previous scan", ""])
    if state == "changed":
        for entry in change.get("details", [])[:20]:
            number = clean(entry.get("number") or "Bill")
            url = entry.get("url")
            link = f"[{number}]({url})" if isinstance(url, str) and url.startswith("https://") else number
            lines.append(f"- **NEW CHANGE** — {link}: {clean(entry.get('description'))} · {official_change_date(entry)}")
            if entry.get("sponsors"):
                lines.append("  - " + "; ".join(sponsor_dates(s) for s in entry["sponsors"]))
        if change.get("total", 0) > 20:
            lines.append(f"_Showing 20 of {change.get('total')} changes._")
    elif state == "no_changes":
        lines.append("_No substantive bill, sponsor, status or future agenda changes since the prior successful scan._")
    else:
        lines.append("_The first comparison will be available after the next successful scan._")
    history = report.get("change_history") or []
    if history:
        lines.extend(["", "## Recent change history (last 30 days of comparisons)", ""])
        for entry in reversed(history[-30:]):
            lines.append(f"- {clean(entry.get('number'))}: {clean(entry.get('description'))} · {official_change_date(entry)}")
        if len(history) > 30:
            lines.append("_More entries in the full JSON report._")
    lines.extend(["", "## Upcoming agenda actions", ""])

    for a in upcoming[:25]:
        title = clean(a.get("title") or "")
        number = clean(a.get("bill") or "")
        bill_link = a.get("bill_url")
        meeting_link = a.get("event_url")
        label = f"{day(a.get('date'))} · {clean(a.get('event') or 'Council event')}"
        bill_label = f"[{number}]({bill_link})" if isinstance(bill_link, str) and bill_link.startswith("https://") else number
        meeting_label = f" · [View meeting]({meeting_link})" if isinstance(meeting_link, str) and meeting_link.startswith("https://") else ""
        lines.append(f"- **{label}** — {bill_label} — {title}{meeting_label}" + (" — NEW CHANGE" if a.get("changed_this_scan") else ""))
        matched = active_by_number.get(a.get("bill"))
        people = a.get("sponsors") or (matched.get("sponsors") if matched else [])
        if people:
            names = "; ".join(
                sponsor_dates(s)
                for s in people
            )
            lines.append(f"  - **Local elected official(s):** {names}")
            introduced = a.get("introduced") or (matched or {}).get("introduced")
            if introduced:
                lines.append(f"  - Introduced: {day(introduced)}")
        else:
            lines.append("  - **Local elected official(s):** See official bill record; local sponsor not found in active list")
        lines.append("")
    if not upcoming:
        lines.append("_No future bill-linked agenda actions are recorded in the latest scan._")
    if len(upcoming) > 25:
        lines.append(f"\n_Only 25 of {len(upcoming)} upcoming items are shown here._")
    lines.extend(["", "## New or newly sponsored this week", ""])
    for rec in recent[:30]:
        lines.append(bill_line(rec))
        lines.append("")
    if not recent:
        lines.append("_No new bills or newly detected sponsorship changes in the latest scan._")
    if len(recent) > 30:
        lines.append(f"\n_Only 30 of {len(recent)} recent items are shown here._")
    lines.extend(["", "## Active bills with a next scheduled agenda item", ""])
    for rec in scheduled[:25]:
        lines.append(bill_line(rec))
        lines.append("")
    if not scheduled:
        lines.append("_No confirmed future agenda items are linked to active bills._")
    lines.extend(["", "## Other active bills — most recently introduced", ""])
    for rec in unscheduled[:30]:
        lines.append(bill_line(rec))
        lines.append("")
    if not unscheduled:
        lines.append("_No other active bills._")
    lines.extend([
        "",
        f"_Showing {min(25,len(scheduled))} active bills with scheduled agenda items and {min(30,len(unscheduled))} other active bills out of {len(active)} active total._",
        "",
        "**[View full machine-readable report](output/daily_report.json)**",
        "",
        "**[Manually run an update](https://github.com/illMilky/cb6-legislative-tracker/actions/workflows/update.yml)**",
        "",
        "Data: NYC Council Legistar API. Information is matched to a neighborhood-level current Council roster; the historical roster is separate. Only confirmed source-linked agenda dates appear.",
        "",
    ])
    return "\n".join(lines)


def main():
    report = json.loads(REPORT.read_text())
    TARGET.write_text(render(report), encoding="utf-8")
    print(f"Rendered {TARGET} with {report['active_count']} active items and {report['new_this_week_count']} recent items")


if __name__ == "__main__":
    main()
