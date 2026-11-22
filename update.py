
import json
import urllib.request

URL = "https://webapi.legistar.com/v1/nyc/Matters?$top=5"

print("CB6 LEGISLATIVE TRACKER")
print("Testing NYC Council data connection...")

request = urllib.request.Request(
    URL,
    headers={"User-Agent": "CB6-Legislative-Tracker/0.1"}
)

try:
    with urllib.request.urlopen(request, timeout=30) as response:
        matters = json.load(response)

    print(f"Connection successful. Retrieved {len(matters)} records.")

    for matter in matters:
        print(f"{matter.get('MatterFile', 'UNKNOWN')} | {matter.get('MatterName', 'Untitled')}")

except Exception as error:
    print(f"Connection failed: {error}")
    raise
  
