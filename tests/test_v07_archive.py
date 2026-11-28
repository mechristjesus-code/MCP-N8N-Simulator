import hashlib
import pathlib
import tempfile
import unittest
import zipfile

from engine.v07_archive import (
    EXPECTED_FILES,
    EXPECTED_SHA256,
    EXPECTED_SIZE,
    extract_archive,
    inspect_archive,
    sha256_file,
)

ROOT = pathlib.Path(__file__).resolve().parents[1]


def make_zip(path, files, prefix=""):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in files.items():
            archive.writestr(prefix + name, data)
    return path


def expected_for(path, files):
    return {
        "expected_sha256": sha256_file(path),
        "expected_size": path.stat().st_size,
        "expected_files": frozenset(files),
    }


class ManifestConsistencyTests(unittest.TestCase):
    def test_constants_match_the_documented_inventory(self):
        readme = (ROOT / "releases" / "v0.7" / "README.md").read_text(encoding="utf-8")
        block = readme.split("```text", 1)[1].split("```", 1)[0]
        documented = {line.strip() for line in block.splitlines() if line.strip()}
        self.assertEqual(documented, set(EXPECTED_FILES))
        self.assertEqual(len(EXPECTED_FILES), 35)
        self.assertIn(EXPECTED_SHA256, readme)
        self.assertIn(f"{EXPECTED_SIZE:,}", readme)


class InspectTests(unittest.TestCase):
    def test_clean_archive_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a", "dir/b.txt": b"b"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            report = inspect_archive(path, **expected_for(path, files))
            self.assertTrue(report.ok, report.failures())
            self.assertEqual(report.files, ["a.txt", "dir/b.txt"])
            self.assertEqual(report.sha256, sha256_file(path))

    def test_checksum_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            report = inspect_archive(
                path,
                expected_sha256="0" * 64,
                expected_size=path.stat().st_size,
                expected_files=frozenset(files),
            )
            self.assertFalse(report.ok)
            self.assertIn("sha256", [check.name for check in report.failures()])

    def test_size_mismatch_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            report = inspect_archive(
                path,
                expected_sha256=sha256_file(path),
                expected_size=1,
                expected_files=frozenset(files),
            )
            self.assertIn("size", [check.name for check in report.failures()])

    def test_missing_and_extra_files_are_reported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(pathlib.Path(tmp) / "ok.zip", {"a.txt": b"a", "c.txt": b"c"})
            report = inspect_archive(
                path,
                expected_sha256=None,
                expected_size=None,
                expected_files=frozenset({"a.txt", "b.txt"}),
            )
            self.assertFalse(report.ok)
            self.assertEqual(report.missing, ["b.txt"])
            self.assertEqual(report.extra, ["c.txt"])
            self.assertIn("manifest", [check.name for check in report.failures()])

    def test_parent_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "evil.zip"
            with zipfile.ZipFile(path, "w") as archive:
                info = zipfile.ZipInfo("placeholder")
                info.filename = "../evil.txt"
                archive.writestr(info, b"evil")
            report = inspect_archive(
                path, expected_sha256=None, expected_size=None, expected_files=None
            )
            self.assertFalse(report.ok)
            self.assertIn("paths_safe", [check.name for check in report.failures()])

    def test_absolute_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "abs.zip"
            with zipfile.ZipFile(path, "w") as archive:
                info = zipfile.ZipInfo("placeholder")
                info.filename = "/etc/passwd"
                archive.writestr(info, b"root")
            report = inspect_archive(
                path, expected_sha256=None, expected_size=None, expected_files=None
            )
            self.assertFalse(report.ok)
            self.assertIn("paths_safe", [check.name for check in report.failures()])

    def test_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = pathlib.Path(tmp) / "link.zip"
            with zipfile.ZipFile(path, "w") as archive:
                info = zipfile.ZipInfo("link")
                info.external_attr = 0o120777 << 16
                archive.writestr(info, "/etc/passwd")
            report = inspect_archive(
                path, expected_sha256=None, expected_size=None, expected_files=None
            )
            self.assertFalse(report.ok)
            self.assertIn("no_symlinks", [check.name for check in report.failures()])

    def test_cache_artifacts_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(
                pathlib.Path(tmp) / "cache.zip",
                {"a.py": b"x", "__pycache__/a.cpython-313.pyc": b"x"},
            )
            report = inspect_archive(
                path, expected_sha256=None, expected_size=None, expected_files=None
            )
            self.assertFalse(report.ok)
            self.assertIn("no_cache_artifacts", [check.name for check in report.failures()])

    def test_single_wrapping_directory_is_normalised(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a", "dir/b.txt": b"b"}
            path = make_zip(pathlib.Path(tmp) / "wrapped.zip", files, prefix="pkg/")
            report = inspect_archive(path, **expected_for(path, files))
            self.assertTrue(report.ok, report.failures())
            self.assertEqual(report.prefix, "pkg/")
            self.assertEqual(report.files, ["a.txt", "dir/b.txt"])

    def test_compression_bomb_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = make_zip(pathlib.Path(tmp) / "bomb.zip", {"zeros.bin": b"\0" * (6 * 1024 * 1024)})
            report = inspect_archive(
                path, expected_sha256=None, expected_size=None, expected_files=None
            )
            self.assertFalse(report.ok)
            self.assertIn("size_limits", [check.name for check in report.failures()])

    def test_missing_archive(self):
        report = inspect_archive("/nonexistent/archive.zip")
        self.assertFalse(report.ok)
        self.assertEqual(report.checks[0].name, "exists")


class ExtractTests(unittest.TestCase):
    def test_dry_run_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            target = pathlib.Path(tmp) / "target"
            report = extract_archive(path, target, dry_run=True, **expected_for(path, files))
            self.assertTrue(report.ok, report.failures())
            self.assertFalse(target.exists())
            self.assertIn("dry_run", [check.name for check in report.checks])

    def test_extract_writes_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"alpha", "dir/b.txt": b"beta"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            target = pathlib.Path(tmp) / "target"
            report = extract_archive(path, target, **expected_for(path, files))
            self.assertTrue(report.ok, report.failures())
            self.assertEqual((target / "a.txt").read_bytes(), b"alpha")
            self.assertEqual((target / "dir" / "b.txt").read_bytes(), b"beta")
            self.assertEqual(report.extracted_to, str(target))

    def test_non_empty_target_is_refused_without_force(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            target = pathlib.Path(tmp) / "target"
            target.mkdir()
            (target / "keep.txt").write_text("keep", encoding="utf-8")
            report = extract_archive(path, target, **expected_for(path, files))
            self.assertFalse(report.ok)
            self.assertEqual((target / "keep.txt").read_text(encoding="utf-8"), "keep")
            self.assertIn("target_available", [check.name for check in report.failures()])

    def test_force_backs_up_existing_target(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            target = pathlib.Path(tmp) / "target"
            target.mkdir()
            (target / "keep.txt").write_text("keep", encoding="utf-8")
            report = extract_archive(path, target, force=True, **expected_for(path, files))
            self.assertTrue(report.ok, report.failures())
            self.assertEqual((target / "a.txt").read_bytes(), b"a")
            backups = list(pathlib.Path(tmp).glob("target.bak-*"))
            self.assertEqual(len(backups), 1)
            self.assertEqual((backups[0] / "keep.txt").read_text(encoding="utf-8"), "keep")

    def test_failed_verification_writes_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            files = {"a.txt": b"a"}
            path = make_zip(pathlib.Path(tmp) / "ok.zip", files)
            target = pathlib.Path(tmp) / "target"
            report = extract_archive(
                path,
                target,
                expected_sha256="0" * 64,
                expected_size=path.stat().st_size,
                expected_files=frozenset(files),
            )
            self.assertFalse(report.ok)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
