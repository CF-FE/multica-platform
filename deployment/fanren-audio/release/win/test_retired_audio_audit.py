"""Synthetic offline checks for the frozen receipt reader."""
import hashlib
import json
from pathlib import Path
import runpy
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


reader = runpy.run_path(str(Path(__file__).with_name("retired-audio-audit.py")))


class Receipt(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()

    def item(self, folder, run, status=0):
        dest = folder / run
        dest.mkdir(parents=True)
        request = dict(api_action="job", run_id=run)
        raw = json.dumps(request).encode()
        (dest/"request.json").write_bytes(raw)
        (dest/"run.json").write_text(json.dumps(dict(request,
            request_sha256=hashlib.sha256(raw).hexdigest(),
            job=dict(finished_utc="finished", actual_exit_code=status, own_job_active_processes_after=0))))
        return dest

    def role(self, run, status=0):
        dest = self.item(self.base, run, status)
        (dest/"attempt.json").write_text(json.dumps(dict(job_id="job", ticket=dict(
            run_id=run, registration_id="registration", grant_id="grant"))))
        return dest

    def test_same_job_distinct_runs(self):
        self.role("old", 1)
        self.role("new")
        self.assertEqual(sorted(r[1] for r in reader["rows"](self.base, 2)), [0, 1])
        with self.assertRaises(ValueError):
            reader["rows"](self.base, 1)

    def test_exit_code_drift_rejects_summary_and_unrelated_lookup(self):
        old = self.role("old", 1)/"run.json"
        new = self.role("new")/"run.json"
        gold = {self.base.name: dict(terminal=2, failed=1, terminal_sha256=sorted(
            hashlib.sha256(p.read_bytes()).hexdigest() for p in (old, new)))}
        pin = hashlib.sha256(json.dumps(gold, sort_keys=True).encode()).hexdigest()
        audit = reader["audit"]
        with patch.dict(audit.__globals__, SCOPES={self.base.name: 2},
                        TERMINAL_SHA256=pin, MAPPING_SHA256=reader["mapping_digest"](
                            {self.base.name: reader["rows"](self.base, 2)})):
            self.assertEqual(audit(self.base.parent), gold)
            self.assertEqual(audit(self.base.parent, "new")[self.base.name]["terminal"], 1)
            changed = json.loads(old.read_text())
            changed["job"]["actual_exit_code"] = 0
            old.write_text(json.dumps(changed))
            for identifier in (None, "old", "new"):
                with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                    audit(self.base.parent, identifier)

    def test_swapped_registration_keeps_summary_but_is_rejected(self):
        files = [self.role(run)/"attempt.json" for run in ("old", "new")]

        def assign(names):
            for path, name in zip(files, names):
                obj = json.loads(path.read_text())
                obj["ticket"]["registration_id"] = name
                path.write_text(json.dumps(obj))

        def records():
            return {self.base.name: reader["rows"](self.base, 2)}

        assign(("reg1", "reg2"))
        summary = reader["report_for"](records())
        pin = hashlib.sha256(json.dumps(summary, sort_keys=True).encode()).hexdigest()
        audit = reader["audit"]
        with patch.dict(audit.__globals__, SCOPES={self.base.name: 2}, TERMINAL_SHA256=pin,
                        MAPPING_SHA256=reader["mapping_digest"](records())):
            self.assertEqual(audit(self.base.parent, "reg1")[self.base.name]["terminal"], 1)
            assign(("reg2", "reg1"))
            self.assertEqual(reader["report_for"](records()), summary)
            for identifier in (None, "reg1", "reg2", "job"):
                with self.subTest(identifier=identifier), self.assertRaises(ValueError):
                    audit(self.base.parent, identifier)

    def test_missing_inflight_and_drift_rejected(self):
        dest = self.role("one")
        terminal = dest/"run.json"
        data = json.loads(terminal.read_text())
        data["job"]["own_job_active_processes_after"] = 1
        terminal.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            reader["rows"](self.base, 1)
        data["job"]["own_job_active_processes_after"] = 0
        terminal.write_text(json.dumps(data))
        (dest/"request.json").write_bytes(b"{}")
        with self.assertRaises(ValueError):
            reader["rows"](self.base, 1)
        terminal.unlink()
        with self.assertRaises(ValueError):
            reader["rows"](self.base, 1)

    def test_single_ticket_read_only(self):
        folder = self.base/"audio-speed-state"
        self.item(folder, "one")
        file = folder/"slots.sqlite"
        db = sqlite3.connect(file)
        db.execute("CREATE TABLE audio_speed_slot_claims (job_id,dispatch,registration_id,grant_id)")
        db.execute("INSERT INTO audio_speed_slot_claims VALUES (?,?,?,?)",
                   ("job", json.dumps({"execution":{"run_id":"one"}}), "registration", "grant"))
        db.commit()
        db.close()
        original = file.read_bytes()
        self.assertEqual(len(reader["rows"](folder, 1)), 1)
        self.assertEqual(original, file.read_bytes())
        (folder/"slots.sqlite-wal").touch()
        with self.assertRaises(ValueError):
            reader["rows"](folder, 1)


if __name__ == "__main__":
    unittest.main()
