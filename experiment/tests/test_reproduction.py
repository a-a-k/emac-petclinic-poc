"""Check standalone orchestration without starting Docker during unit tests."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from reproduce import ROOT, isolated_environment, pair_commands, run


class ReproductionTests(unittest.TestCase):
    def test_environment_uses_pinned_images_and_an_isolated_project(self):
        with patch.dict(os.environ, {"COMPOSE_PROJECT_NAME": "existing-user-project",
                                    "APP_IMAGE_PREFIX": "private/image",
                                    "JAVA_IMAGE": "untrusted:latest"}):
            first = isolated_environment()
            second = isolated_environment()
        self.assertNotEqual(first["COMPOSE_PROJECT_NAME"], "existing-user-project")
        self.assertNotEqual(first["COMPOSE_PROJECT_NAME"], second["COMPOSE_PROJECT_NAME"])
        self.assertEqual(first["APP_IMAGE_PREFIX"], first["COMPOSE_PROJECT_NAME"])
        self.assertNotIn("ghcr.io", first["APP_IMAGE_PREFIX"])
        self.assertIn("@sha256:", first["JAVA_IMAGE"])

    def test_primary_and_all_secondary_stages_use_the_same_pair(self):
        output = ROOT / "artifacts" / "test-reproduction"
        commands = list(pair_commands(output, "confirmatory", 3, 834029))
        self.assertEqual(len(commands), 5)
        self.assertIn("--defer-secondary", commands[0])
        self.assertIn("834029", commands[0])
        self.assertEqual([cmd[2] for cmd in commands[1:]],
                         ["ablations", "negative-cases", "robustness", "finalize"])
        for command in commands[1:]:
            self.assertIn(output / "run" / "confirmatory" / "pair-03", command)
        self.assertNotIn("--allow-invalid", commands[-1])

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("reproduce.execute") as execute:
                with self.assertRaises(FileExistsError):
                    run(Path(directory), "pilot", 1, 824027)
                execute.assert_not_called()


if __name__ == "__main__":
    unittest.main()
