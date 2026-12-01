import subprocess
import sys
import unittest
from importlib.metadata import version


class ModuleCommandTests(unittest.TestCase):
    def run_cli(self, *arguments):
        return subprocess.run(
            [sys.executable, "-m", "ghost_musician", *arguments],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_help(self):
        for arguments in [(), ("--help",)]:
            with self.subTest(arguments=arguments):
                result = self.run_cli(*arguments)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn("usage: ghost-musician", result.stdout)
                self.assertEqual(result.stderr, "")

    def test_version_matches_installed_package(self):
        result = self.run_cli("--version")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), f"ghost-musician {version('ghost-musician')}")
        self.assertEqual(result.stderr, "")

    def test_unknown_argument_fails(self):
        result = self.run_cli("--unknown")
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, "")
        self.assertIn("unrecognized arguments: --unknown", result.stderr)
