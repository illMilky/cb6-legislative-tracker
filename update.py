import json
import os
import urllib.parse
import urllib.request

print('CB6 LEGISLATIVE TRACKER')
print('Testing authenticated NYC Council API...')

token = os.environ.get('NYC_LEGISTAR_TOKEN')

if not token:
    raise RuntimeError('NYC_LEGISTAR_TOKEN is missing')

base_url = 'https://webapi.legistar.com/v1/nyc/Matters'
params = urllib.parse.urlencode({
    "token": token,
    "$top": 5,
    "$orderby": "MatterIntroDate desc"
})

url = f'{base_url}?{params}'

request = urllib.request.Request(
    url,
    headers={'User-Agent': 'CB6-Legislative-Tracker/0.1'}
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        matters = json.load(response)

    print(f'SUCCESS: Retrieved {len(matters)} NYC Council records')

    for matter in matters:
        print('---')
        print('Bill:', matter.get('MatterFile', 'Unknown'))
        print('Title:', matter.get('MatterName', 'Unknown'))
        print('Status:', matter.get('MatterStatusName', 'Unknown'))

except urllib.error.HTTPError as error:
    print(f'API request failed with HTTP {error.code}')
    raise

print("\nTESTING BILL SPONSORS")

params = urllib.parse.urlencode({
    "token": token,
    "$top": 100,
    "$orderby": "MatterIntroDate desc"
})

request = urllib.request.Request(
    f"{base_url}?{params}",
    headers={"User-Agent": "CB6-Legislative-Tracker/0.1"}
)

with urllib.request.urlopen(request, timeout=30) as response:
    recent_matters = json.load(response)

candidates = [
    m for m in recent_matters
    if str(m.get("MatterFile", "")).startswith(("Int ", "Res "))
]

print("Introductions/resolutions found:", len(candidates))

for matter in candidates[:10]:
    matter_id = matter["MatterId"]
    sponsor_url = f"{base_url}/{matter_id}/Sponsors?" + urllib.parse.urlencode({"token": token})
    sponsor_request = urllib.request.Request(sponsor_url, headers={"User-Agent": "CB6-Legislative-Tracker/0.1"})
    with urllib.request.urlopen(sponsor_request, timeout=30) as response:
        sponsors = json.load(response)
    print("---")
    print("Bill:", matter.get("MatterFile"))
    print("Title:", matter.get("MatterName"))
    print("Sponsors found:", len(sponsors))
    for sponsor in sponsors:
        print("Sponsor:", sponsor.get("MatterSponsorName"))
print("Sponsor ID:", sponsor.get("MatterSponsorNameId"))
print("Sequence:", sponsor.get("MatterSponsorSequence"))
