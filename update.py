"""NYC Council data-health and recent-activity snapshot.

This is a discovery-stage report, NOT a CB6-filtered legislative inventory.
It samples the most recently introduced matters and does not infer votes,
scheduled hearings, or district relevance.
"""
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://webapi.legistar.com/v1/nyc/Matters"
HEADERS = {"User-Agent": "CB6-Legislative-Tracker/0.2"}
OUT = Path("output")
OUT.mkdir(exist_ok=True)


def get_json(url, params):
    query = urllib.parse.urlencode(params)
    request = urllib.request.Request(f"{url}?{query}", headers=HEADERS)
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)


def main():
    token = os.environ.get("NYC_LEGISTAR_TOKEN")
    if not token:
        raise RuntimeError("NYC_LEGISTAR_TOKEN secret is missing")

    now = dt.datetime.now(dt.timezone.utc)
    # Keep the API call small while the CB6 representative roster is unverified.
    matters = get_json(BASE, {
        "token": token, "$top": 100, "$orderby": "MatterIntroDate desc"
    })
    if not isinstance(matters, list):
        raise RuntimeError("Unexpected API response: expected a list")
    if not matters:
        raise RuntimeError("No matters returned; refusing to publish empty snapshot")

    candidates = [
        m for m in matters
        if str(m.get("MatterFile") or "").startswith(("Int ", "Res "))
    ]
    current = {}
    for matter in candidates:
        matter_id = matter.get("MatterId")
        if matter_id is None:
            continue
        current[str(matter_id)] = {
            "id": matter_id,
            "number": matter.get("MatterFile"),
            "title": matter.get("MatterName"),
            "status": matter.get("MatterStatusName"),
            "introduced": matter.get("MatterIntroDate"),
            "last_modified": matter.get("MatterLastModifiedUtc"),
        }

    previous_path = OUT / "previous_snapshot.json"
    previous = {}
    if previous_path.exists():
        try:
            loaded = json.loads(previous_path.read_text())
            previous = loaded.get("records", {})
        except (ValueError, OSError):
            print("WARNING: Previous snapshot unreadable; change counts unavailable")

    added = sorted(set(current) - set(previous))
    modified = sorted(
        key for key in set(current) & set(previous)
        if current[key] != previous[key]
    )
    removed_from_sample = len(set(previous) - set(current))
    # Sample membership changes are NOT legislative removals.
    first_run = not previous_path.exists()
    activity = [
        {"kind": "NEW_TO_SAMPLE", **current[key]} for key in added
    ] + [
        {"kind": "CHANGED", **current[key]} for key in modified
    ]

    report = {
        "generated_at_utc": now.isoformat(),
        "source": "NYC Council Legistar API",
        "scope": "Latest 100 introduced matters; Int/Res only; NOT CB6 filtered",
        "sampled_matters": len(matters),
        "sampled_bills_resolutions": len(current),
        "baseline_available": not first_run,
        "new_to_sample": len(added) if not first_run else None,
        "changed_in_sample": len(modified) if not first_run else None,
        "left_sample": removed_from_sample if not first_run else None,
        "activity": activity if not first_run else [],
    }
    (OUT / "daily_report.json").write_text(json.dumps(report, indent=2) + "\n")
    previous_path.write_text(json.dumps({
        "generated_at_utc": now.isoformat(), "records": current
    }, indent=2) + "\n")

    print("\nCB6 LEGISLATIVE TRACKER // DISCOVERY")
    print("=" * 44)
    print("Source              : NYC Council Legistar")
    print("Scope               : Latest 100 matters (NOT CB6-filtered)")
    print(f"Records sampled     : {len(matters)}")
    print(f"Bills/resolutions   : {len(current)}")
    if first_run:
        print("Changes             : Baseline established; none inferred")
    else:
        print(f"New to sample       : {len(added)}")
        print(f"Changed in sample   : {len(modified)}")
        print(f"Left sample         : {removed_from_sample} (not withdrawn)")
    print(f"Checked UTC         : {now.strftime('%Y-%m-%d %H:%M')}")
    print("Votes/upcoming      : Not collected yet")
    print("CB6 representative filter: Not implemented yet")
    print("=" * 44)


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, ValueError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)
