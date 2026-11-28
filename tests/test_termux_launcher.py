import os
import pathlib
import subprocess
import tempfile
import unittest


ROOT = pathlib.Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "scripts" / "run_mcp_server.sh"


class TermuxLauncherTests(unittest.TestCase):
    def test_launcher_has_portable_bash_shebang_and_valid_syntax(self):
        script = LAUNCHER.read_text()
        self.assertTrue(script.startswith("#!/usr/bin/env bash\n"))
        result = subprocess.run(
            ["bash", "-n", str(LAUNCHER)], capture_output=True, text=True
        )
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_launcher_executes_venv_server_from_repository_root(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            scripts_dir = root / "scripts"
            python_dir = root / ".venv" / "bin"
            scripts_dir.mkdir()
            python_dir.mkdir(parents=True)

            launcher = scripts_dir / "run_mcp_server.sh"
            launcher.write_text(LAUNCHER.read_text())
            launcher.chmod(0o755)

            fake_python = python_dir / "python"
            fake_python.write_text(
                "#!/usr/bin/env bash\n"
                "printf '%s\\n' \"$*\" > \"$LAUNCH_LOG\"\n"
                "printf '%s\\n' \"$PWD\" >> \"$LAUNCH_LOG\"\n"
            )
            fake_python.chmod(0o755)

            log_path = root / "launch.log"
            environment = os.environ.copy()
            environment["LAUNCH_LOG"] = str(log_path)
            result = subprocess.run(
                [str(launcher)], capture_output=True, text=True, env=environment
            )

            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(
                log_path.read_text().splitlines(),
                ["-m engine.mcp_server", str(root)],
            )

    def test_launcher_reports_missing_optional_environment(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = pathlib.Path(temp_dir)
            scripts_dir = root / "scripts"
            scripts_dir.mkdir()
            launcher = scripts_dir / "run_mcp_server.sh"
            launcher.write_text(LAUNCHER.read_text())
            launcher.chmod(0o755)

            result = subprocess.run(
                [str(launcher)], capture_output=True, text=True
            )

            self.assertNotEqual(result.returncode, 0)
            self.assertIn("bash install.sh --mcp", result.stderr)


if __name__ == "__main__":
    unittest.main()
