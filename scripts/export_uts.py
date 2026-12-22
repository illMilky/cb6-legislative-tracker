"""Additive UTS export; never modifies native data."""
import datetime as dt
import hashlib
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo
from jsonschema import Draft202012Validator, FormatChecker

TARGET = Path("integration/latest.json")
DASHBOARD = Path("integration/dashboard.json")
SOURCE = "nyc_council"
def utc(value):
    return dt.datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")
def stable(*parts):
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()
def build(report, previous, failed=False):
    now = utc(dt.datetime.now(dt.timezone.utc).isoformat())
    stamp = utc(report["generated_at_utc"])
    old = {m["id"]: m for m in previous.get("metrics", [])}
    same = previous.get("last_successful_update") == stamp
    metrics = []
    for key, label in [("active_count","Active bills"),("new_this_week_count","New this week"),("upcoming_actions_count","Upcoming agenda actions")]:
        value = report[key]
        prior = old.get(key, {}).get("previous_value" if same else "value")
        metrics.append(dict(id=key,label=label,value=value,unit="count",previous_value=prior,delta=value-prior if isinstance(prior,(int,float)) else None,observation_date=dt.datetime.fromisoformat(stamp).astimezone(ZoneInfo("America/New_York")).date().isoformat(),source_id=SOURCE,status="stale" if failed else "current"))
    events = {}
    for a in report["upcoming_actions"]:
        day = a["date"][:10]
        ident = stable(day,a.get("event"),a.get("event_url"),a.get("bill"))
        events[ident] = dict(id=ident,title=f"{a['bill']} — {a.get('event') or 'Council agenda'}",start=day,end=None,category="legislative_agenda",source_id=SOURCE,url=a["event_url"])
    changes = {}
    if not failed:
        for c in report["change_summary"].get("details", []):
            kind = {"newly_tracked":"added","no_longer_tracked":"removed"}.get(c["type"],"modified")
            ident = stable(c["type"],c["number"],c.get("description"),c["detected_at_utc"])
            changes[ident] = dict(id=ident,title=f"{c['number']}: {c.get('description') or c['type']}",kind=kind,detected_at=utc(c["detected_at_utc"]),source_id=SOURCE,record_id=c["number"])
    return dict(schema_version="1.0.0",tracker_id="cb6-legislative",tracker_name="Forest Hills / Rego Park Legislative Tracker",last_checked_at=now,last_successful_update=stamp,status="failed" if failed else "healthy",sources=[dict(id=SOURCE,name="NYC Council Legistar API",url=report["source_links"]["api"])],metrics=metrics,changes=list(changes.values()),events=list(events.values()),data=report,errors=[dict(code="refresh_failed",message="Legislative refresh failed; retained previous report.",source_id=SOURCE,occurred_at=now)] if failed else [])
def compact_feed(result):
    """Additive UTS 1.0.0 projection for personal dashboard; full feed remains canonical."""
    report=result["data"]
    # Keep all agenda and new bill details, but omit the entire active inventory and historical changes.
    return {**result,"data": {
        "projection_version": 1,
        "generated_at_utc": report["generated_at_utc"],
        "scope": report["scope"],
        "new_this_week": report["new_this_week"],
        "upcoming_actions": report["upcoming_actions"],
        "active_count": report["active_count"],
        "new_this_week_count": report["new_this_week_count"],
        "upcoming_actions_count": report["upcoming_actions_count"],
    }}

def main():
    failed = "--failed" in sys.argv
    previous = json.loads(TARGET.read_text()) if TARGET.exists() else {}
    report = json.loads(Path("output/daily_report.json").read_text())
    result = build(report, previous, failed)
    schema = json.loads(Path("schemas/1.0.0.json").read_text())
    validator=Draft202012Validator(schema,format_checker=FormatChecker())
    compact=compact_feed(result)
    validator.validate(result)
    validator.validate(compact)
    TARGET.parent.mkdir(exist_ok=True)
    for path, payload in ((TARGET,result),(DASHBOARD,compact)):
        temp=path.with_suffix(".tmp")
        temp.write_text(json.dumps(payload,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
        temp.replace(path)
if __name__ == "__main__":
    main()
