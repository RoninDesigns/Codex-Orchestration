from __future__ import annotations

import importlib.util
from pathlib import Path
import tempfile
import unittest


REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "scripts" / "prepare_trusted_candidate.py"
SPEC = importlib.util.spec_from_file_location("prepare_trusted_candidate", SCRIPT)
assert SPEC and SPEC.loader
PREPARE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PREPARE)


class PrepareTrustedCandidateTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary = tempfile.TemporaryDirectory()
        self.root = Path(self.temporary.name)
        self.trusted = self.root / "trusted"
        self.candidate = self.root / "candidate"
        self.output = self.root / "verified"
        for source in (self.trusted, self.candidate):
            for relative in PREPARE.TRUSTED_PATHS:
                path = source / relative
                if Path(relative).suffix:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(f"{source.name}:{relative}\n", encoding="utf-8")
                else:
                    path.mkdir(parents=True, exist_ok=True)
                    (path / "control.txt").write_text(
                        f"{source.name}:{relative}\n", encoding="utf-8"
                    )
        plugin = self.candidate / "plugins" / "payload.py"
        plugin.parent.mkdir(parents=True)
        plugin.write_text("candidate payload\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def test_trusted_controls_replace_candidate_controls_and_keep_payload(self) -> None:
        PREPARE.prepare(self.trusted, self.candidate, self.output)
        for relative in PREPARE.TRUSTED_PATHS:
            trusted_path = self.trusted / relative
            output_path = self.output / relative
            if trusted_path.is_dir():
                self.assertEqual(
                    (output_path / "control.txt").read_text(encoding="utf-8"),
                    (trusted_path / "control.txt").read_text(encoding="utf-8"),
                )
            else:
                self.assertEqual(
                    output_path.read_text(encoding="utf-8"),
                    trusted_path.read_text(encoding="utf-8"),
                )
        self.assertEqual(
            (self.output / "plugins" / "payload.py").read_text(encoding="utf-8"),
            "candidate payload\n",
        )

    def test_trusted_symlink_and_existing_output_fail_closed(self) -> None:
        trusted_script = self.trusted / "scripts" / "control.txt"
        trusted_script.unlink()
        trusted_script.symlink_to(self.trusted / "AGENTS.md")
        with self.assertRaisesRegex(PREPARE.PreparationError, "symlink"):
            PREPARE.prepare(self.trusted, self.candidate, self.output)
        self.assertFalse(self.output.exists())

        trusted_script.unlink()
        trusted_script.write_text("trusted\n", encoding="utf-8")
        self.output.mkdir()
        with self.assertRaisesRegex(PREPARE.PreparationError, "must not already exist"):
            PREPARE.prepare(self.trusted, self.candidate, self.output)


if __name__ == "__main__":
    unittest.main()
