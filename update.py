import json
import urllib.request

URL = "https://data.cityofnewyork.us/resource/6ctv-n46c.json?$limit=5"

print("CB6 LEGISLATIVE TRACKER")
print("Testing NYC Open Data connection...")

request = urllib.request.Request(
    URL,
    headers={"User-Agent": "CB6-Legislative-Tracker/0.1"}
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        records = json.load(response)

    print(f"SUCCESS: Retrieved {len(records)} records")

    for record in records:
        print("---")
        print("Bill:", record.get("file_num", "Unknown"))
        print("Title:", record.get("name", "Unknown"))
        print("Status:", record.get("status", "Unknown"))

except Exception as error:
    print(f"ERROR: {error}")
    raise
