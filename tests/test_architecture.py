import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import update
from scripts import export_uts
from jsonschema import Draft202012Validator, FormatChecker

class SessionTests(unittest.TestCase):
    def test_session_year_rollover(self):
        self.assertEqual(update.session_windows(dt.date(2026,12,31),update.ROSTER),[("2026-01-01","2027-01-01")])
        self.assertEqual(update.session_windows(dt.date(2027,1,1),update.ROSTER),[("2026-01-01","2027-01-01"),("2027-01-01","2028-01-01")])
        self.assertEqual(len(update.session_windows(dt.date(2029,12,31),update.ROSTER)),4)
        with self.assertRaises(RuntimeError):
            update.session_windows(dt.date(2030,1,1),update.ROSTER)

    def test_prior_year_retained_and_duplicate_id_removed(self):
        first={"MatterId":1,"MatterFile":"Int 001-2026"}
        second={"MatterId":2,"MatterFile":"Res 001-2027"}
        with patch.object(update,"paged",side_effect=[[first],[first,second,{"MatterId":3,"MatterFile":"Other"}]]) as query:
            rows=update.collect_matters(dt.date(2027,1,1),"test-token")
        self.assertEqual([x["MatterId"] for x in rows],[1,2])
        self.assertIn("2026-01-01",query.call_args_list[0].args[2]["$filter"])
        self.assertIn("2027-01-01",query.call_args_list[1].args[2]["$filter"])

    def test_archive_idempotent_and_preserves_older_entries(self):
        a={"detected_at_utc":"2026-01-01T00:00:00Z","number":"Int 001-2026"}
        b={"detected_at_utc":"2026-12-01T00:00:00Z","number":"Res 001-2026"}
        self.assertEqual(update.merge_history([a,b],[b],[a]),[a,b])

    def test_atomic_write(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"archive.json"
            update.atomic_json(path,{"entries":[{"number":"Int 1"}]})
            self.assertEqual(json.loads(path.read_text())["entries"][0]["number"],"Int 1")
            self.assertFalse(path.with_suffix(".tmp").exists())

class FeedTests(unittest.TestCase):
    def test_projection_success_failure_and_unchanged(self):
        day="2026-12-22"
        bill={"number":"Int 001-2026","title":"Test","sponsors":[]}
        agenda={"bill":bill["number"],"date":day,"title":"Test","event":"Committee","event_url":"https://example.org/meeting"}
        report={"generated_at_utc":"2026-12-22T12:00:00+00:00","scope":"Session","active_count":1,"new_this_week_count":1,"upcoming_actions_count":1,
                "active":[bill],"new_this_week":[bill],"upcoming_actions":[agenda],"change_history":[{}],"change_summary":{"details":[]},
                "source_links":{"api":"https://council.nyc.gov/legislation/api/"}}
        schema=json.loads(Path("schemas/1.0.0.json").read_text())
        validator=Draft202012Validator(schema,format_checker=FormatChecker())
        success=export_uts.build(report,{})
        for result in [success,export_uts.build(report,success),export_uts.build(report,success,True)]:
            projection=export_uts.compact_feed(result)
            validator.validate(result)
            validator.validate(projection)
            self.assertEqual(projection["status"],result["status"])
            self.assertEqual(projection["last_successful_update"],result["last_successful_update"])
            self.assertEqual(projection["metrics"],result["metrics"])
            self.assertEqual(projection["data"]["new_this_week"],[bill])
            self.assertEqual(projection["data"]["upcoming_actions"],[agenda])
            self.assertNotIn("active",projection["data"])
            self.assertNotIn("change_history",projection["data"])
            self.assertIn("active",result["data"])
            if result["status"]=="failed":
                self.assertTrue(all(m["status"]=="stale" for m in projection["metrics"]))

if __name__=="__main__":
    unittest.main()
