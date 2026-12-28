"""Offline release check. No service, credentials, tickets, or ledger writes."""
from hashlib import sha256
import importlib.util
from pathlib import Path
import subprocess
from types import ModuleType
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4


HERE = Path(__file__).resolve().parent
REPOS = HERE.parents[1]
CLIENT = "3d42f2682020329f6ae1bbda6ac3afdf026c8063"
PIN = "29c3a7d4b4e325f05b7154b05c7c1ce1aed7aedc79b43e67705b24a10366c853"


def checked_client(raw):
    if sha256(raw).hexdigest() != PIN:
        raise ValueError("visual client release mismatch")
    mod = ModuleType("visual_client")
    mod.__file__ = str(HERE / "visual_client.py")
    exec(compile(raw, mod.__file__, "exec"), vars(mod))
    return mod


class WriterPair(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = subprocess.check_output([
            "git", "--no-replace-objects", "-C", REPOS / "workflow-by-multica",
            "cat-file", "blob", CLIENT + ":authorization/guard_writer.py"])
        cls.client = checked_client(cls.raw)
        spec = importlib.util.spec_from_file_location("platform_writer", HERE / "guard_writer.py")
        cls.server = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.server)

    def test_project_installation_selects_audited_client(self):
        installer = REPOS / "fanren-work/deployment/fanren-visual/install.command"
        lines = installer.read_text().splitlines()
        for field, expected in (("client_rev", CLIENT), ("pin", PIN)):
            self.assertEqual([s for s in lines if s.startswith(field+"=")], [field+"="+expected])
        with self.assertRaisesRegex(ValueError, "release mismatch"):
            checked_client((HERE / "guard_writer.py").read_bytes())

    def test_operation_compatibility(self):
        project = str(uuid4())
        subject = dict(operation_id="fixture", resource="one", version="1")
        for action in ("cover.produce", "artifact.freeze", "cover.adopt"):
            with self.subTest(action=action):
                self.assertEqual(self.client.operation(action, subject, project),
                                 self.server.operation(action, subject, project))
        history = self.server._load_compatibility()
        prior = self.client.T001_SUBJECT
        for record in (history["subject"], prior):
            self.assertEqual(self.server.operation(history["action"], record, record["project_id"]),
                             history["execution"])
        self.assertEqual(self.client.operation(history["action"], prior, prior["project_id"]),
                         history["execution"])

    def test_visual_client_attestation_and_wrong_pair(self):
        action = "cover.produce"
        subject = dict(operation_id="fixture", resource="one", version="1")
        actor = dict(project=str(uuid4()), issue=str(uuid4()), workspace=str(uuid4()))
        answer, review = str(uuid4()), str(uuid4())
        scope = "native_" + answer.replace("-", "")
        execution = self.server.operation(action, subject, actor["project"])
        rule = dict(id=scope, decision_id=scope, action=action, review_ref=dict(id=review),
                    executions=[execution])
        context = (actor, "", [rule])
        effect = Mock()
        with patch.object(self.client, "authorize", return_value=("", None, {})) as authorize, \
             patch.object(self.client, "request", return_value=dict(execution=execution, status="writer_returned")):
            self.client.run_attested(action, subject, effect, context=context)
            with patch.dict(rule, decision_id="wrong"), self.assertRaises(PermissionError):
                self.client.run_attested(action, subject, effect, context=context)
            authorize.assert_called_once()
        with patch.object(self.server, "authorize") as authorize, self.assertRaises(PermissionError):
            self.server.run_attested(action, subject, effect, context=context)
        authorize.assert_not_called()
        effect.assert_called_once_with(execution, answer, review)


if __name__ == "__main__":
    unittest.main()
