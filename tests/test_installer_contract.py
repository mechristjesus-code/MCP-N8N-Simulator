import pathlib
import os
import subprocess
import tempfile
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

    def _run_isolated_installer(self, *args):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            installer = root / "install.sh"
            installer.write_text(INSTALLER.read_text())
            (root / "VERSION").write_text("test\n")
            (root / "requirements-mcp.txt").write_text("mcp[cli]>=2.3.0,<3.0\n")

            fake_python = root / "fake-python"
            fake_python.write_text(
                """#!/usr/bin/env bash
set -eu
printf 'host:%s\\n' "$*" >> "$INSTALL_CALLS"
if [[ "$1" == "-m" && "$2" == "venv" ]]; then
  envdir="$3"
  mkdir -p "$envdir/bin"
  cat > "$envdir/bin/python" <<'PY'
#!/usr/bin/env bash
set -eu
printf 'venv:%s\\n' "$*" >> "$INSTALL_CALLS"
PY
  chmod +x "$envdir/bin/python"
fi
"""
            )
            fake_python.chmod(0o755)

            calls_file = root / "calls.log"
            environment = os.environ.copy()
            environment.update(
                {
                    "INSTALL_CALLS": str(calls_file),
                    "PATH": f"/usr/bin:/bin:{environment.get('PATH', '')}",
                    "PYTHON_BIN": str(fake_python),
                }
            )
            result = subprocess.run(
                ["bash", str(installer), *args],
                cwd=root,
                env=environment,
                capture_output=True,
                text=True,
            )
            calls = calls_file.read_text().splitlines() if calls_file.exists() else []
            return result, calls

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

    def test_default_install_creates_venv_without_invoking_pip(self):
        result, calls = self._run_isolated_installer()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(calls, ["host:-m venv .venv"])

    def test_mcp_option_invokes_only_the_declared_optional_install(self):
        result, calls = self._run_isolated_installer("--mcp")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            calls,
            [
                "host:-m venv .venv",
                "venv:-m pip install -r requirements-mcp.txt",
            ],
        )


if __name__ == "__main__":
    unittest.main()
