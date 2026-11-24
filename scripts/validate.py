import json, sys
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
root = Path(__file__).resolve().parents[1]
schema = json.loads((root / "schemas/1.0.0.json").read_text())
Draft202012Validator.check_schema(schema)
validator = Draft202012Validator(schema, format_checker=FormatChecker())
for path in sys.argv[1:] or [str(root / "examples/latest.json")]:
    data = json.loads(Path(path).read_text())
    validator.validate(data)
    for key in ("sources", "metrics", "changes", "events"):
        ids = [x["id"] for x in data[key]]
        if len(ids) != len(set(ids)):
            raise ValueError(f"Duplicate IDs in {key}")
    sources = {x["id"] for x in data["sources"]}
    for key in ("metrics", "changes", "events", "errors"):
        for item in data[key]:
            if item["source_id"] is not None and item["source_id"] not in sources:
                raise ValueError(f"Unknown source in {key}")
    print(f"Valid: {path}")
