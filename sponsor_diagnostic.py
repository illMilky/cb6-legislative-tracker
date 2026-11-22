"""Diagnostic sponsor match against the CB6 official representative directory.

Run manually in GitHub Actions. This diagnostic does NOT publish CB6 totals.
It checks a bounded sample of recent Int/Res matters and reports exact name
matches; a zero-match result is inconclusive, not proof of zero legislation.
"""
import datetime as dt
import json
import os
import re
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "https://webapi.legistar.com/v1/nyc/Matters"
HEADERS = {"User-Agent": "CB6-Legislative-Tracker/0.3"}
ROSTER = json.loads(Path("config/cb6_council_roster.json").read_text())


def api(url, token, **params):
    query = urllib.parse.urlencode({"token": token, **params})
    request = urllib.request.Request(f"{url}?{query}", headers=HEADERS)
    with urllib.request.urlopen(request, timeout=45) as response:
        return json.load(response)


def norm(name):
    return re.sub(r"[^a-z0-9]", "", str(name or "").casefold())


def main():
    token = os.environ.get("NYC_LEGISTAR_TOKEN")
    if not token:
        raise RuntimeError("NYC_LEGISTAR_TOKEN secret is missing")
    matters = api(BASE, token, **{"$top": 100, "$orderby": "MatterIntroDate desc"})
    if not isinstance(matters, list) or not matters:
        raise RuntimeError("Missing/invalid recent matters response")
    candidates = [m for m in matters if
                  str(m.get("MatterFile") or "").startswith(("Int ", "Res "))
                  and m.get("MatterId") is not None][:30]
    if not candidates:
        raise RuntimeError("No eligible Int/Res matters in sample")

    alias_to_member = {
        norm(alias): member for member in ROSTER["members"]
        for alias in member["aliases"]
    }
    matches, observed = [], set()
    for matter in candidates:
        sponsors = api(f'{BASE}/{matter["MatterId"]}/Sponsors', token)
        if not isinstance(sponsors, list):
            raise RuntimeError("Unexpected sponsors response")
        found = []
        for sponsor in sponsors:
            name = sponsor.get("MatterSponsorName")
            if name:
                observed.add(str(name))
            member = alias_to_member.get(norm(name))
            if member:
                found.append({
                    "district": member["district"], "member": member["name"],
                    "api_sponsor_name": name,
                    "sequence": sponsor.get("MatterSponsorSequence"),
                    "sponsor_name_id": sponsor.get("MatterSponsorNameId"),
                })
        if found:
            matches.append({
                "matter_id": matter["MatterId"],
                "number": matter.get("MatterFile"),
                "title": matter.get("MatterName"),
                "matched_members": found,
            })
    report = {
        "checked_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": "Diagnostic: up to 30 Int/Res from latest 100 matters; NOT full CB6 inventory",
        "roster_source": ROSTER["source_url"],
        "checked_matters": len(candidates),
        "matched_matters": len(matches),
        "matches": matches,
        "observed_sponsor_names": sorted(observed),
        "notes": [
            "Zero matches do not imply zero CB6 legislation.",
            "Exact name matching may miss API name variants.",
            "Full current-session collection and sponsor-role verification are pending."
        ]
    }
    out = Path("output")
    out.mkdir(exist_ok=True)
    (out / "sponsor_diagnostic.json").write_text(json.dumps(report, indent=2) + "\n")
    print("CB6 SPONSOR MATCH DIAGNOSTIC")
    print("Roster: CB6 official elected-officials directory")
    print(f"Matters checked: {len(candidates)}")
    print(f"Matters with matched CB6 sponsors: {len(matches)}")
    for item in matches:
        names = ", ".join(m["member"] for m in item["matched_members"])
        print(f'  {item["number"]}: {names}')
    print("Full session tracking: NOT IMPLEMENTED")


if __name__ == "__main__":
    main()
