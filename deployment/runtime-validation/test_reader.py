from pathlib import Path
import runpy
import tempfile
import unittest

api = runpy.run_path(str(Path(__file__).with_name("reader.py")))


class RuntimeValidation(unittest.TestCase):
    def test_both_copies_and_wrong_scope(self):
        full = api["ROOT"] / "skills" / api["NAME"]
        evidence = api["evidence"](api["ROOT"], "a" * 40)
        self.assertEqual(len(evidence["roles"]), 2)
        self.assertEqual({r[api["NAME"]] for r in evidence["roles"].values()}, {"full", "review"})
        with tempfile.TemporaryDirectory() as tmp:
            review = Path(tmp).resolve()
            text = evidence["excerpts"][api["NAME"]]
            self.assertNotIn("approve_release.py", text)
            self.assertIn("Get-AuthenticodeSignature", text)
            (review / "SKILL.md").write_bytes(text.encode())
            for path, access, wrong in ((full, "full", "review"), (review, "review", "full")):
                result = api["inspect"](path, access)
                self.assertEqual(result["tree"], api["PINS"][access])
                with self.assertRaises(ValueError):
                    api["inspect"](path, wrong)

    def test_tampering_and_extra_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            file = folder / "SKILL.md"
            file.write_bytes(b"other")
            with self.assertRaises(ValueError):
                api["inspect"](folder, "review")
            (folder / "other.py").write_bytes(b"")
            with self.assertRaises(ValueError):
                api["read_copy"](folder)
