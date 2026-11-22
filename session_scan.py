"""Incremental full-session NYC Council sponsor inventory.

Scans 2024-2026 Int/Res matters in batches, never labels partial data complete.
Run repeatedly until scan_complete=true; subsequent runs recheck all matters
in batches, with full reconciliation after each completed pass.
"""
import concurrent.futures
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://webapi.legistar.com/v1/nyc/Matters"
OUT = Path("output")
OUT.mkdir(exist_ok=True)
STATE = OUT / "cb6_scan_state.json"
REPORT = OUT / "cb6_inventory.json"
ROSTER = json.loads(Path("config/cb6_council_roster.json").read_text())
START = "2024-01-01"
END = "2026-12-31"
PAGE = 500
BATCH = int(os.getenv("CB6_SCAN_BATCH", "150"))


def fetch(url, token, params=None):
    query = urllib.parse.urlencode({"token": token, **(params or {})})
    request = urllib.request.Request(url + "?" + query, headers={
        "User-Agent": "CB6-Legislative-Tracker/0.4"})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(request, timeout=40) as response:
                data = json.load(response)
            if not isinstance(data, list):
                raise RuntimeError("Unexpected API collection format")
            return data
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError):
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def normalize(value):
    return re.sub(r"[^a-z0-9]", "", str(value or "").casefold())


def main():
    token = os.environ.get("NYC_LEGISTAR_TOKEN")
    if not token:
        raise RuntimeError("NYC_LEGISTAR_TOKEN secret missing")
    if BATCH < 1 or BATCH > 500:
        raise ValueError("CB6_SCAN_BATCH must be between 1 and 500")
    aliases = {
        normalize(alias): member for member in ROSTER["members"]
        for alias in member["aliases"]
    }
    all_matters = {}
    offset = 0
    while True:
        page = fetch(BASE, token, {
            "$top": PAGE, "$skip": offset,
            "$filter": "MatterIntroDate ge datetime'2024-01-01' and MatterIntroDate lt datetime'2027-01-01'",
            "$orderby": "MatterIntroDate asc"
        })
        for m in page:
            if (m.get("MatterId") is not None
                    and str(m.get("MatterFile") or "").startswith(("Int ", "Res "))
                    and START <= str(m.get("MatterIntroDate") or "")[:10] <= END):
                all_matters[str(m["MatterId"])] = m
        offset += len(page)
        if len(page) < PAGE:
            break
        if offset > 100000:
            raise RuntimeError("Unexpectedly large session query")

    if not all_matters:
        raise RuntimeError("Session query returned no Int/Res matters")
    ids = sorted(all_matters, key=int)
    old = {}
    if STATE.exists():
        old = json.loads(STATE.read_text())
    completed = old.get("sponsors_by_id", {})
    if not isinstance(completed, dict):
        raise RuntimeError("Invalid saved scan state")
    # A complete pass begins again to detect sponsor changes.
    pending = [i for i in ids if i not in completed]
    if not pending:
        completed = {}
        pending = ids
    target = pending[:BATCH]

    def check(mid):
        sponsors = fetch(f"{BASE}/{mid}/Sponsors", token)
        matches = []
        for sponsor in sponsors:
            member = aliases.get(normalize(sponsor.get("MatterSponsorName")))
            if member:
                matches.append({
                    "member": member["name"], "district": member["district"],
                    "api_name": sponsor.get("MatterSponsorName"),
                    "sponsor_id": sponsor.get("MatterSponsorNameId"),
                    "sequence": sponsor.get("MatterSponsorSequence")
                })
        return mid, matches

    # Fail the whole batch rather than save a misleading partial update.
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
        results = list(pool.map(check, target))
    for mid, matches in results:
        completed[mid] = matches

    remaining = [i for i in ids if i not in completed]
    done = not remaining
    stamp = dt.datetime.now(dt.timezone.utc).isoformat()
    STATE.write_text(json.dumps({
        "session_start": START, "last_scan_utc": stamp,
        "sponsors_by_id": completed
    }, indent=2) + "\n")

    # Never publish partial inventory or silently discard existing records.
    if done:
        records = []
        for mid in ids:
            matches = completed[mid]
            if matches:
                m = all_matters[mid]
                records.append({
                    "id": m["MatterId"], "number": m.get("MatterFile"),
                    "title": m.get("MatterName"), "status": m.get("MatterStatusName"),
                    "introduced": m.get("MatterIntroDate"),
                    "last_modified": m.get("MatterLastModifiedUtc"),
                    "legislative_session": ("2024-2025" if str(m.get("MatterIntroDate") or "")[:4] in ("2024", "2025") else "2026-2027"),
                    "sponsors": matches
                })
        previous = {}
        if REPORT.exists():
            previous = {str(r["id"]): r for r in json.loads(REPORT.read_text()).get("records", [])}
        current = {str(r["id"]): r for r in records}
        report = {
            "generated_at_utc": stamp,
            "scope": "NYC Council 2024-2026 introductions; provisional current CB6 roster; historical representative coverage not verified",
            "roster_source": ROSTER["source_url"],
            "session_start": START, "session_end": END, "scan_complete": True,
            "historical_roster_verified": False,
            "session_matters_checked": len(ids),
            "tracked_legislation": len(records),
            "new_since_previous_complete_scan": (
                len(current.keys() - previous.keys()) if previous else None),
            "changed_since_previous_complete_scan": (
                sum(current[k] != previous[k] for k in current.keys() & previous.keys())
                if previous else None),
            "records": records
        }
        REPORT.write_text(json.dumps(report, indent=2) + "\n")
    print("CB6 COUNCIL // 2024-2026 SPONSOR SCAN")
    print("Historical representative coverage: NOT VERIFIED")
    print(f"Session Int/Res discovered : {len(ids)}")
    print(f"Sponsors checked this run  : {len(target)}")
    print(f"Session matters remaining  : {len(remaining)}")
    print(f"Complete inventory         : {'YES' if done else 'NOT YET'}")
    if done:
        print(f"Matched CB6 legislation    : {len(records)}")
    else:
        print("Inventory totals withheld until full scan completes")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"SCAN FAILED (no new report published): {exc}", file=sys.stderr)
        raise
