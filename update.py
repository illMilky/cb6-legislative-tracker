"""Daily Forest Hills / Rego Park NYC Council legislative monitor."""
import concurrent.futures, datetime as dt, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT="https://webapi.legistar.com/v1/nyc"; OUT=Path("output"); OUT.mkdir(exist_ok=True)
CACHE=OUT/"live_sponsor_cache.json"; SNAP=OUT/"live_previous_snapshot.json"; REPORT=OUT/"daily_report.json"
ARCHIVE=OUT/"change_history.json"
ROSTER=json.loads(Path("config/cb6_council_roster.json").read_text())
HEADERS={"User-Agent":"GovMeetingsLegistarAPI","Accept":"application/json"}
TERMINAL=("enacted","adopted","filed (end of session)","withdrawn","vetoed","failed","rejected","law")
def norm(x): return re.sub(r"[^a-z0-9]","",str(x or "").casefold())
def api(path,token,params=None):
    q=urllib.parse.urlencode({"token":token,**(params or {})}); req=urllib.request.Request(f"{ROOT}/{path}?{q}",headers=HEADERS)
    for n in range(5):
        try:
            with urllib.request.urlopen(req,timeout=50) as res: data=json.load(res)
            if not isinstance(data,list): raise RuntimeError(f"Unexpected collection response: {path}")
            return data
        except urllib.error.HTTPError as e:
            if e.code in (401,403):
                # Never log the request URL, token, or raw response body.
                try:
                    body=e.read(4096).decode("utf-8",errors="replace").casefold()
                except Exception:
                    body=""
                if any(s in body for s in ("invalid token","token is invalid","expired token","token has expired","invalid api key","invalid access token")):
                    hint="response indicates an invalid or expired credential"
                elif any(s in body for s in ("access denied","request blocked","web application firewall","cloudflare","akamai")):
                    hint="response indicates an access denial or gateway block; credential validity unconfirmed"
                else:
                    hint="provider rejected the request; credential validity unconfirmed"
                raise RuntimeError(f"Legistar {path}: HTTP {e.code}; {hint}. Check the NYC Council API credential and provider availability.") from None
            if e.code not in (429,500,502,503,504) or n==4: raise RuntimeError(f"Legistar {path}: HTTP {e.code}") from None
            time.sleep(min(2**n,20))
        except (urllib.error.URLError,TimeoutError):
            if n==4: raise RuntimeError(f"Legistar {path}: network request failed after 5 attempts") from None
            time.sleep(min(2**n,20))
def paged(path,token,params,size=500):
    out=[]; skip=0
    while True:
        page=api(path,token,{**params,"$top":size,"$skip":skip}); out.extend(page)
        if len(page)<size: return out
        skip+=len(page)
        if skip>20000: raise RuntimeError(f"Unexpectedly large {path} response")
def active(status):
    s=str(status or "").strip().casefold()
    return not any(x in s for x in TERMINAL)
def bill_url(m):
    mid=m.get("MatterId"); guid=m.get("MatterGuid")
    return f"https://legistar.council.nyc.gov/gateway.aspx?M=L&ID={mid}" if mid is not None else "https://legistar.council.nyc.gov/Legislation.aspx"
def sponsor_signature(record):
    return sorted((str(s.get("district")), str(s.get("role"))) for s in record.get("sponsors", []))

def future_agenda(record, today):
    return {(str(a.get("date") or "")[:10], str(a.get("event") or ""), str(a.get("item_action") or ""))
            for a in record.get("upcoming_actions", [])
            if str(a.get("date") or "")[:10] >= today.isoformat()}

def change_summary(current, previous, today, prior_stamp, stamp):
    # Compare substantive changes only: not scan times, links or metadata.
    if not prior_stamp:
        return {"state": "baseline", "previous_scan": None, "counts": {}, "details": []}
    counts = {"newly_tracked": 0, "no_longer_tracked": 0, "status_changed": 0,
              "sponsorship_changed": 0, "agenda_added": 0, "agenda_removed": 0}
    details = []
    def add(kind, record, description):
        counts[kind] += 1
        details.append({"type": kind, "number": record.get("number"),
                        "title": record.get("title"), "url": record.get("url"),
                        "description": description, "detected_at_utc": stamp, "introduced": record.get("introduced"), "sponsors": record.get("sponsors", []), "record_modified_utc": record.get("last_modified")})
    for mid in sorted(set(current) - set(previous)):
        add("newly_tracked", current[mid], "Newly matched bill or resolution")
    for mid in sorted(set(previous) - set(current)):
        add("no_longer_tracked", previous[mid], "No longer in the tracked roster results")
    for mid in sorted(set(current) & set(previous)):
        latest, older = current[mid], previous[mid]
        if latest.get("status") != older.get("status"):
            add("status_changed", latest,
                "Status: {} → {}".format(older.get("status") or "Unknown", latest.get("status") or "Unknown"))
        if sponsor_signature(latest) != sponsor_signature(older):
            before = {(s.get("member"), s.get("role")) for s in older.get("sponsors", [])}
            after = {(s.get("member"), s.get("role")) for s in latest.get("sponsors", [])}
            description = "; ".join(["Added: {} ({})".format(*x) for x in sorted(after-before)] + ["Removed: {} ({})".format(*x) for x in sorted(before-after)])
            add("sponsorship_changed", latest, description or "Local sponsor or role changed")
        new_actions, old_actions = future_agenda(latest, today), future_agenda(older, today)
        for date, event, _ in sorted(new_actions - old_actions):
            add("agenda_added", latest, "Agenda added: {} · {}".format(date, event))
        for date, event, _ in sorted(old_actions - new_actions):
            add("agenda_removed", latest, "Future agenda item removed: {} · {}".format(date, event))
    total = sum(counts.values())
    return {"state": "changed" if total else "no_changes", "previous_scan": prior_stamp,
            "total": total, "counts": counts, "details": details,
            "details_truncated": 0}

def session_windows(today, roster):
    """Query one introduction year at a time within the explicitly verified session."""
    session=roster["legislative_session"]
    start=dt.date.fromisoformat(session["start"])
    end=dt.date.fromisoformat(session["end_exclusive"])
    if not start <= today < end:
        raise RuntimeError("No verified legislative session configured for today; preserving prior report")
    return [(max(start,dt.date(year,1,1)).isoformat(),
             min(end,dt.date(year+1,1,1)).isoformat())
            for year in range(start.year,today.year+1)]

def collect_matters(today, token):
    rows={}
    for start,end in session_windows(today,ROSTER):
        for m in paged("Matters",token,{"$filter":f"MatterIntroDate ge datetime'{start}' and MatterIntroDate lt datetime'{end}'","$orderby":"MatterIntroDate desc"}):
            if m.get("MatterId") is not None and str(m.get("MatterFile") or "").startswith(("Int ","Res ")):
                rows[str(m["MatterId"])]=m
    return list(rows.values())

def merge_history(*groups):
    """Stable, idempotent append-only history; never prune the persistent archive."""
    entries={}
    for group in groups:
        for entry in group:
            key=json.dumps(entry,sort_keys=True,ensure_ascii=False)
            entries[key]=entry
    return sorted(entries.values(),key=lambda x:str(x.get("detected_at_utc") or ""))

def atomic_json(path, value):
    temp=path.with_suffix(".tmp")
    temp.write_text(json.dumps(value,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    temp.replace(path)

def main():
    token=os.environ.get("NYC_LEGISTAR_TOKEN","").strip()
    if not token: raise RuntimeError("NYC_LEGISTAR_TOKEN secret is missing")
    now=dt.datetime.now(dt.timezone.utc); today=now.astimezone(ZoneInfo('America/New_York')).date()
    session=ROSTER["legislative_session"]
    aliases={norm(a):m for m in ROSTER["members"] for a in m["aliases"]}
    matters=collect_matters(today,token)
    if not matters: raise RuntimeError("No current-session Int/Res returned; preserving prior report")
    cache=json.loads(CACHE.read_text()).get("records",{}) if CACHE.exists() else {}
    refresh=[m for m in matters if cache.get(str(m["MatterId"]),{}).get("date_schema") != 1 or cache[str(m["MatterId"])].get("last_modified")!=m.get("MatterLastModifiedUtc")]
    def sponsors(m):
        rows=api(f"Matters/{m['MatterId']}/Sponsors",token); found=[]; seen=set()
        first_all=min([s.get("MatterSponsorSequence") for s in rows if isinstance(s.get("MatterSponsorSequence"),(int,float))],default=None)
        for s in rows:
            member=aliases.get(norm(s.get("MatterSponsorName")))
            if not member: continue
            key=(member["district"],s.get("MatterSponsorNameId"),s.get("MatterSponsorSequence"))
            if key in seen: continue
            seen.add(key); found.append({"member":member["name"],"district":member["district"],"neighborhoods":member.get("neighborhoods",[]),"api_name":s.get("MatterSponsorName"),"sponsor_id":s.get("MatterSponsorNameId"),"sequence":s.get("MatterSponsorSequence"),"sponsor_record_modified_utc":s.get("MatterSponsorLastModifiedUtc")})
        for x in found: x["role"]="Prime sponsor" if first_all is not None and x["sequence"]==first_all else "Co-sponsor"
        return str(m["MatterId"]),{"last_modified":m.get("MatterLastModifiedUtc"),"sponsors":found,"date_schema":1}
    if refresh:
        with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
            for mid,val in pool.map(sponsors,refresh): cache[mid]=val
    current={}
    for m in matters:
        mid=str(m["MatterId"]); matched=cache.get(mid,{}).get("sponsors",[])
        if not matched: continue
        current[mid]={"id":m["MatterId"],"number":m.get("MatterFile"),"title":m.get("MatterName"),"status":m.get("MatterStatusName"),"introduced":m.get("MatterIntroDate"),"passed":m.get("MatterPassedDate"),"enacted":m.get("MatterEnactmentDate"),"last_modified":m.get("MatterLastModifiedUtc"),"sponsors":matched,"url":bill_url(m),"active":active(m.get("MatterStatusName"))}
    if not current:
        raise RuntimeError("No local sponsored matters matched the configured roster; preserving prior report")
    # Link confirmed future Council events to their agenda matter IDs.
    end_date=today+dt.timedelta(days=60)
    events=paged("Events",token,{"$filter":f"EventDate ge datetime'{today.isoformat()}' and EventDate lt datetime'{end_date.isoformat()}'","$orderby":"EventDate asc"},200)
    def event_items(e): return e,api(f"Events/{e['EventId']}/EventItems",token)
    linked={}
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for e,items in pool.map(event_items,[e for e in events if e.get("EventId") is not None]):
            for item in items:
                mid=str(item.get("EventItemMatterId") or "")
                if mid not in current: continue
                linked.setdefault(mid,[]).append({"date":e.get("EventDate"),"event":e.get("EventBodyName") or e.get("EventName"),"event_name":e.get("EventName"),"item_action":item.get("EventItemTitle") or item.get("EventItemActionName"),"event_url":e.get("EventInSiteURL") if str(e.get("EventInSiteURL") or "").startswith("https://") else "https://legistar.council.nyc.gov/Calendar.aspx"})
    for mid,r in current.items():
        r["upcoming_actions"]=sorted(linked.get(mid,[]),key=lambda x:x.get("date") or "")
        r["next_action"]=r["upcoming_actions"][0] if r["upcoming_actions"] else None
    # This one normalized snapshot is the canonical set of matched legislative records.
    previous_snapshot=json.loads(SNAP.read_text()) if SNAP.exists() else {}
    previous=previous_snapshot.get("records",{})
    prior_stamp=previous_snapshot.get("generated_at_utc")
    stamp=now.isoformat()
    for mid, record in current.items():
        older=previous.get(mid,{})
        old_sponsors={(s.get("district"),s.get("role")):s for s in older.get("sponsors",[])}
        record["first_seen_at_utc"]=older.get("first_seen_at_utc") or (prior_stamp if mid in previous else stamp)
        record["first_seen_is_baseline"]=older.get("first_seen_is_baseline",mid in previous or not prior_stamp)
        for s in record["sponsors"]:
            old=old_sponsors.get((s.get("district"),s.get("role")))
            s["first_seen_at_utc"]=(old.get("first_seen_at_utc") or prior_stamp) if old else stamp
            s["first_seen_is_baseline"]=old.get("first_seen_is_baseline",True) if old else not bool(prior_stamp)
    changes=change_summary(current,previous,today,prior_stamp,stamp)
    previous_report=json.loads(REPORT.read_text()) if REPORT.exists() else {}
    archived=json.loads(ARCHIVE.read_text()).get("entries",[]) if ARCHIVE.exists() else []
    archive=merge_history(archived,previous_report.get("change_history") or [],changes.get("details",[]))
    history=archive
    history=[x for x in history if str(x.get("detected_at_utc") or "")[:10] >= (today-dt.timedelta(days=30)).isoformat()]
    changed_numbers={x.get("number") for x in changes.get("details",[])}
    for record in current.values():
        record["changed_this_scan"]=record.get("number") in changed_numbers
    week=(today-dt.timedelta(days=7)).isoformat()
    sponsor_changed={mid for mid in set(current)&set(previous) if sponsor_signature(current[mid])!=sponsor_signature(previous[mid])}
    new=[r for mid,r in current.items() if str(r.get("introduced") or "")[:10]>=week or mid in sponsor_changed or any(not s.get("first_seen_is_baseline",True) and str(s.get("first_seen_at_utc") or "")[:10]>=week for s in r.get("sponsors",[]))]
    active_rows=[r for r in current.values() if r["active"]]
    active_rows.sort(key=lambda r:(r["next_action"] is None,(r["next_action"] or {}).get("date") or "9999",r.get("introduced") or ""))
    new.sort(key=lambda r:r.get("introduced") or "",reverse=True)
    upcoming=sorted([{"bill":r["number"],"title":r["title"],"bill_url":r["url"],"sponsors":r["sponsors"],"introduced":r["introduced"],"changed_this_scan":r["changed_this_scan"],**a} for r in current.values() for a in r["upcoming_actions"]],key=lambda x:x.get("date") or "")
    stamp=now.isoformat()
    report={"change_history":history,"change_summary":changes,"generated_at_utc":stamp,"source":"NYC Council Legistar API","scope":f"Current-session {session['label']} Int/Res sponsored or co-sponsored by configured Forest Hills / Rego Park Council roster; historical roster coverage is separate.","roster_as_of":ROSTER.get("as_of"),"source_links":{"api":"https://council.nyc.gov/legislation/api/","legislation":"https://legistar.council.nyc.gov/"},"data_health":{"matters_scanned":len(matters),"sponsor_records_refreshed":len(refresh),"local_sponsored_matters":len(current),"events_scanned":len(events),"upcoming_actions_linked":len(upcoming),"historical_roster_verified":False},"active_count":len(active_rows),"new_this_week_count":len(new),"upcoming_actions_count":len(upcoming),"active":active_rows,"new_this_week":new,"upcoming_actions":upcoming}
    atomic_json(REPORT,report)
    atomic_json(SNAP,{"generated_at_utc":stamp,"records":current})
    atomic_json(CACHE,{"generated_at_utc":stamp,"records":cache})
    atomic_json(ARCHIVE,{"schema_version":1,"entries":archive})
    print("FOREST HILLS / REGO PARK // NYC COUNCIL MONITOR")
    print(f"Matters scanned: {len(matters)} | Sponsor records refreshed: {len(refresh)}")
    print(f"Local matters: {len(current)} | Active: {len(active_rows)} | New this week: {len(new)} | Upcoming actions: {len(upcoming)}")
    print(f"Events scanned: {len(events)} | Updated UTC: {stamp} | Historical roster: NOT INCLUDED")
if __name__=="__main__":
    try: main()
    except Exception as exc:
        print(f"UPDATE FAILED (previous report preserved): {exc}",file=sys.stderr); sys.exit(1)
