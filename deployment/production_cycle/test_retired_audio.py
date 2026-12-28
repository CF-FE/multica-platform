"""Exercise the retired Mac dispatch surface without using a host, grant or network."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4

import retire_audio as retired


class RetiredAudio(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.release = self.root/"production"/"release"
        for name, data in retired.sources().items():
            p = self.release/name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        self.entry = self.release/"production_cycle/entry.py"
        self.audio = str(uuid4())
        self.cover = str(uuid4())
        policy = dict(project_id=str(uuid4()), workspace_id=str(uuid4()))
        (self.root/"pilot.json").write_text(json.dumps(policy))
        with sqlite3.connect(self.root/"source.sqlite3") as db:
            db.execute("CREATE TABLE fanren_outcome_units(id,snapshot)")
            for reg, scene in [(self.audio,"audio.targeted-rework"),(self.cover,"cover.internal_review")]:
                db.execute("INSERT INTO fanren_outcome_units VALUES(?,?)",
                           (reg,json.dumps(dict(policy, scene=scene, sample_kind="natural"))))
        (self.release/"fanren-cover/cover_cycle.py").write_text(
            'import sys\ndef cli(root): print(*sys.argv[1:])\n')

    def invoke(self,*args):
        return subprocess.run([sys.executable,"-IB",self.entry,*args],capture_output=True,text=True,env={})

    def test_production_stopped_before_credentials_or_worker(self):
        self.assertFalse((self.release/"fanren-audio").exists())
        for command in ("record-role","role-check","assembly-plan","adopt-role","sign-role",
                        "recheck","after","renew","resume","repair-preview"):
            result = self.invoke("audio",command,self.audio)
            self.assertNotEqual(result.returncode,0)
            self.assertIn("retired", result.stderr)

    def test_callback_preserves_cover_and_ignores_audio(self):
        for reg in (self.audio,self.cover):
            result = self.invoke("after",reg)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertEqual(result.stdout.strip(), "" if reg==self.audio else "after "+reg)

    def test_unknown_lookup_does_not_write_or_create(self):
        db = self.root/"source.sqlite3"
        before = db.read_bytes()
        self.assertNotEqual(self.invoke("audio","inspect",str(uuid4())).returncode,0)
        self.assertEqual(db.read_bytes(),before)
        db.unlink()
        self.assertNotEqual(self.invoke("audio","inspect",self.audio).returncode,0)
        self.assertFalse(db.exists())

    def test_pending_receipt_prevents_retirement(self):
        with sqlite3.connect(self.root/"source.sqlite3") as db:
            db.executescript("CREATE TABLE outbox(receipt);INSERT INTO outbox VALUES(NULL);")
        with self.assertRaisesRegex(ValueError, "pending receipt"):
            retired.ledger(self.root)
