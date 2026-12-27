import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from install import HERE, stop_new


class StopNew(unittest.TestCase):
    def test_only_disable_the_reviewed_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            folder = root / "cover"
            folder.mkdir()
            policy = folder / "policy.json"
            source = root / "source"
            source.mkdir()
            (source / "policy.json").write_bytes((HERE / "test-policy.json").read_bytes())
            self.enterContext(patch("install.HERE", source))
            approved = json.loads((source / "policy.json").read_bytes())
            policy.write_text(json.dumps(dict(approved, enabled=True)))
            stop_new(root)
            self.assertIs(json.loads(policy.read_bytes())["enabled"], False)
            inode = policy.stat().st_ino
            stop_new(root)
            self.assertEqual(policy.stat().st_ino, inode)
            for change in (dict(project="another"), dict(enabled=1)):
                other = json.dumps({**approved, **change})
                policy.write_text(other)
                with self.assertRaisesRegex(ValueError, "unreviewed"):
                    stop_new(root)
                self.assertEqual(policy.read_text(), other)
