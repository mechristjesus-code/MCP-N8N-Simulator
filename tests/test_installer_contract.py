import pathlib
import subprocess
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "install.sh"


class InstallerContractTests(unittest.TestCase):
    def test_installer_has_portable_bash_shebang_and_valid_syntax(self):
        script = INSTALLER.read_text()
        self.assertTrue(script.startswith("#!/usr/bin/env bash\n"))
        result = subprocess.run(
            ["bash", "-n", str(INSTALLER)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_help_describes_networked_option(self):
        result = subprocess.run(
            ["bash", str(INSTALLER), "--help"], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("--mcp", result.stdout)
        self.assertIn("network required", result.stdout)

    def test_optional_sdk_install_is_gated_and_pip_is_not_upgraded(self):
        script = INSTALLER.read_text()
        gate = 'if [[ "$INSTALL_MCP" == 1 ]]; then'
        self.assertIn(gate, script)
        before_gate, after_gate = script.split(gate, maxsplit=1)
        self.assertNotIn("pip install", before_gate)
        self.assertIn("pip install -r requirements-mcp.txt", after_gate)
        self.assertNotIn("pip install --upgrade pip", script)


if __name__ == "__main__":
    unittest.main()
