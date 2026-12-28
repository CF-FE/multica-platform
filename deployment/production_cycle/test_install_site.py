"""Release checks with synthetic bindings and no live deployment."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import install


class SiteRelease(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.deployment = self.root / "deployment"
        self.private = self.root / "private.json"
        self.base = self.root / "production"
        self.site = dict(install.SITE, files=["entry.py", "private.json"],
                         private_input="private.json", project_files={"tool.py": "project/tool.py"})
        older = {"entry.py": b"old", "private.json": b"{}", "tool.py": b"test"}
        newer = dict(older, **{"entry.py": b"new"})
        for kind, files in (("baseline", older), ("candidate", newer)):
            digest = install.release_id(files.items())
            self.site[kind] = digest
            folder = self.base / digest
            folder.mkdir(parents=True)
            for name, raw in files.items():
                (folder / name).write_bytes(raw)
        self.deployment.mkdir()
        (self.deployment / "entry.py").write_bytes(b"new")
        (self.root / "project").mkdir()
        (self.root / "project/tool.py").write_bytes(b"test")
        self.active = self.base / "active"
        self.active.write_text(self.site["baseline"] + "\n")

    def inspect(self):
        return install.compare_active(self.site, self.root, self.deployment, self.root)

    def test_inspection_and_restored_pair(self):
        for release, changed in (("baseline", ["entry.py"]), ("candidate", []), ("baseline", ["entry.py"])):
            self.active.write_text(self.site[release] + "\n")
            before = self.active.read_bytes()
            self.assertEqual(self.inspect()["changed"], changed)
            self.assertEqual(self.active.read_bytes(), before)
        self.assertFalse(self.private.exists())
        with self.assertRaises(ValueError):
            install.assemble(self.site, self.deployment, self.root, self.private)

    def test_retired_legacy_actions_forbidden_before_any_write(self):
        for action in ("stage", "enable", "rollback", "restore-previous"):
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, "retired"):
                install.deploy(install.ROOT, action)
        self.assertFalse((self.base / ".lock").exists())

    def test_cover_verification_still_supported(self):
        with patch("retire_audio.verify", return_value={"verified": True}) as verify:
            self.assertTrue(install.deploy(install.ROOT, "verify")["verified"])
            verify.assert_called_once_with(install.ROOT)

    def test_unexpected_and_changed_files(self):
        folder = self.base / self.site["baseline"]
        extra = folder / "extra.py"
        extra.write_text("unexpected")
        with self.assertRaisesRegex(ValueError, "unexpected"):
            self.inspect()
        extra.unlink()
        (folder / "entry.py").write_text("different")
        with self.assertRaisesRegex(ValueError, "active release digest"):
            self.inspect()

    def test_project_drift_and_redirect(self):
        path = self.root / "project/tool.py"
        path.write_text("changed")
        with self.assertRaisesRegex(ValueError, "candidate differs"):
            self.inspect()
        path.unlink()
        path.symlink_to(self.base / self.site["baseline"] / "tool.py")
        with self.assertRaisesRegex(ValueError, "physical file"):
            self.inspect()

    def test_invalid_config(self):
        p = self.root / "site.json"
        for overrides in (dict(python="/safe;danger"), dict(root="relative"),
                          dict(files=["../outside", "private.json"]), dict(files=["private.json"] * 2),
                          dict(project_files={"tool.py": "/outside"}), dict(candidate="invalid")):
            p.write_text(json.dumps(dict(self.site, **overrides)))
            with self.subTest(change=overrides), self.assertRaises(ValueError):
                install.load_site(p)
