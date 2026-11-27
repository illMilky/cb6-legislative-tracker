"""Render the next two workweeks of official NYC Council agenda matches for GitHub Mobile/printing.

Friday briefing covers the following two Monday–Friday workweeks in America/New_York. Source is the verified
daily report, not guessed hearings or meeting times.
"""
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

REPORT = Path("output/daily_report.json")
TARGET = Path("WEEKLY_CALENDAR.md")
EASTERN = ZoneInfo("America/New_York")


def text(value):
    return " ".join(str(value or "").replace("[", "(").replace("]", ")").split())


def date_only(value):
    try:
        return dt.date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return None


def url_link(label, url):
    if isinstance(url, str) and url.startswith("https://"):
        return f"[{label}]({url})"
    return label


def render(report):
    stamp = report.get("generated_at_utc")
    if not isinstance(stamp, str):
        raise ValueError("Missing report update timestamp")
    instant = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if instant.tzinfo is None:
        raise ValueError("Report timestamp must include UTC offset")
    local = instant.astimezone(EASTERN)
    # Anchor to the most recent Friday; a manual scan keeps the same briefing window.
    friday = local.date() - dt.timedelta(days=(local.weekday() - 4) % 7)
    monday = friday + dt.timedelta(days=3)
    end_friday = monday + dt.timedelta(days=11)
    upcoming = report.get("upcoming_actions")
    active = report.get("active")
    if not isinstance(upcoming, list) or not isinstance(active, list):
        raise ValueError("Verified report has no event or active bill list")

    matching = [item for item in upcoming if (when := date_only(item.get("date"))) is not None and monday <= when <= end_friday and when.weekday() < 5]
    matching.sort(key=lambda item: (date_only(item.get("date")), text(item.get("event")), text(item.get("bill"))))
    # The upcoming-action table can contain multiple bills at the same meeting.
    # Keep one line per bill/event combination, without losing agenda links.
    seen = set()
    deduped = []
    for item in matching:
        key = (item.get("date"), item.get("event"), item.get("event_url"), item.get("bill"), item.get("event_time"), item.get("meeting_time"))
        if key not in seen:
            seen.add(key)
            deduped.append(item)

    sponsors = {}
    for bill in active:
        sponsors[bill.get("number")] = bill.get("sponsors") or []

    change = report.get("change_summary") or {}
    state = change.get("state")
    if state == "changed":
        indicator = "CHANGED — {} legislative update(s) since the previous scan".format(change.get("total", 0))
    elif state == "no_changes":
        indicator = "NO CHANGES since the previous scan"
    else:
        indicator = "CHANGE CHECK PENDING — available after next successful scan"

    lines = [
        "# Two-Week Legislative Calendar",
        "",
        "**Forest Hills / Rego Park · NYC Council**",
        "",
        f"**Coverage:** {monday:%b %d, %Y} – {end_friday:%b %d, %Y} (Monday–Friday only, Eastern Time)",
        "",
        f"**Last scan:** {local:%b %d, %Y at %I:%M %p ET}",
        "",
        f"**Latest scan comparison:** {indicator}",
        "",
        f"**Officially scheduled agenda matches in this period:** {len(deduped)}",
        "",
        "> Includes only the next two workweeks of NYC Council agenda items linked to legislation sponsored/co-sponsored by the configured local Council roster. An agenda listing does not necessarily mean a hearing or vote. Check the official meeting link before attending.",
        "",
    ]

    if not deduped:
        lines.extend(["## No confirmed agenda matches in this period", "", "No tracked bills or resolutions currently appear on an upcoming official Council agenda during these two Monday–Friday workweeks.", ""])
    else:
        current_date = None
        for item in deduped:
            date = date_only(item.get("date"))
            if date != current_date:
                week = 1 if date < monday + dt.timedelta(days=7) else 2
                previous_week = None if current_date is None else (1 if current_date < monday + dt.timedelta(days=7) else 2)
                if week != previous_week:
                    lines.extend([f"## Week {week}", ""])
                lines.extend([f"### {date:%A, %B %d}", ""])
                current_date = date
            bill = text(item.get("bill") or "Bill number unavailable")
            title = text(item.get("title") or "Title unavailable")
            event = text(item.get("event") or "Council meeting")
            meeting_url = item.get("event_url")
            bill_url = item.get("bill_url")
            local_sponsors = item.get("sponsors") or sponsors.get(item.get("bill")) or []
            by = "; ".join(text(s.get("member")) + " — " + text(s.get("role") or "Sponsor") for s in local_sponsors)
            lines.extend([
                f"**{url_link(event, meeting_url)}**",
                "",
                f"- **Bill:** {url_link(bill, bill_url)} — {title}",
                f"- **Local sponsor(s):** {by or 'See official bill record'}",
                "- **Time:** Not supplied in this tracker; check official meeting notice",
                "",
            ])

    lines.extend([
        "---",
        "",
        "**Printing:** Open this page in a browser and use Print / Save as PDF. No printer or automatic print delivery is configured.",
        "",
        "**[Full legislative dashboard](DASHBOARD.md)** · **[Raw official-source report](output/daily_report.json)**",
        "",
        "_Source: NYC Council Legistar. Friday noon briefing snapshot; schedules may change after publication. Check the live dashboard and official meeting notices for later changes._",
        "",
    ])
    return "\n".join(lines)


def main():
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    TARGET.write_text(render(report), encoding="utf-8")
    print(f"Generated {TARGET}")


if __name__ == "__main__":
    main()
