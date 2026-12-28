"""No service, database, credentials or production calls."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parent))
import guard_writer as writer


class History(unittest.TestCase):
    def setUp(self):
        self.policy = writer._load_compatibility()
        r = self.policy
        self.subject = s = r["subject"]
        self.id = r["execution"]
        self.cfg = dict(auto_bound=True, action=r["action"], workspace=s["workspace_id"],
                        project=s["project_id"], issue=s["issue_id"], agent=r["agent"],
                        max_uses=1, purpose=r["purpose"], valid_until=r["until"],
                        subjects=[s], executions=[r["execution"]])

    def op(self, subject):
        return writer.operation(self.policy["action"], subject, self.cfg["project"])

    def test_original_and_replacement_share_one_identity(self):
        original = dict(self.subject, issue_id="01a29102-9ef6-7976-830f-79c2f0d475af",
                        grant_id="01a2918a-9da3-7108-a738-62455f384c02")
        for s in original, self.subject:
            self.assertEqual(self.op(s), "d2e8b55f-2d08-535c-a14b-9b45dd60ca53")
        writer.check_compatibility(self.cfg, self.id)
        for overrides in [dict(issue=original["issue_id"]), dict(subjects=[original]),
                          dict(agent=str(uuid4())), dict(project=str(uuid4())),
                          dict(max_uses=2), dict(auto_bound=False),
                          dict(valid_until="2027-01-03T03:41:01Z")]:
            with self.subTest(overrides=overrides), self.assertRaises(ValueError):
                writer.check_compatibility(dict(self.cfg, **overrides), self.id)

    def test_prevent_duplicate_by_each_independent_selector(self):
        other = dict(operation_id="other", version="other", resource="other")
        for action in ("recording.claim", "recording.produce"):
            for selector in [dict(operation_id=self.subject["operation_id"].split("/")[0]+"/changed"),
                             dict(resource=self.subject["resource"]),
                             *[dict(version=v) for v in self.policy["versions"]]]:
                cfg = dict(self.cfg, subjects=[dict(other, **selector)], action=action)
                with self.subTest(action=action, selector=selector), self.assertRaises(ValueError):
                    writer.check_compatibility(cfg, str(uuid4()))
        for id_ in self.policy["blocked"]:
            with self.assertRaises(ValueError):
                writer.check_compatibility(self.cfg, id_)

    def test_missing_tampered_and_redirected_release(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(writer, "ROOT", Path(tmp)):
            path = writer._compatibility_path()
            for state in ("absent", "substituted", "symlink"):
                if state == "substituted":
                    path.write_bytes(b'{"schema":1}')
                if state == "symlink":
                    path.unlink()
                    path.symlink_to(Path(__file__).resolve().with_name(path.name))
                with self.subTest(state=state):
                    with self.assertRaises(ValueError):
                        self.op(self.subject)
                    for execution in (self.id, str(uuid4()), *self.policy["blocked"]):
                        with self.assertRaises(ValueError):
                            writer.check_compatibility(self.cfg, execution)
                    independent = dict(self.subject, version="other", operation_id="other")
                    writer.check_compatibility(dict(self.cfg, issue=str(uuid4()), subjects=[independent]),
                                                self.op(independent))
                    writer.check_compatibility(dict(self.cfg, project=str(uuid4())), str(uuid4()))
                    writer.check_compatibility(dict(self.cfg, action="cover.produce"), str(uuid4()))


if __name__ == "__main__":
    unittest.main()
