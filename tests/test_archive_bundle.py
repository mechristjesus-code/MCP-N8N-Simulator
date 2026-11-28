import hashlib
import tempfile
import unittest
import zipfile
from pathlib import Path

from scripts.archive_bundle import BundleError, install_bundle, preflight_bundle


def make_zip(path, member="readme.txt", content=b"synthetic archive"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(member, content)
    return path


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class ArchiveBundleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.source = self.root / "source"
        self.destination = self.root / "destination"
        self.manifest = self.root / "SHA256SUMS.txt"
        self.source.mkdir()
        make_zip(self.source / "one.zip", content=b"one")
        make_zip(self.source / "two.zip", content=b"two")
        self.write_manifest()

    def tearDown(self):
        self.temp.cleanup()

    def write_manifest(self, rows=None):
        if rows is None:
            rows = [(sha256(self.source / name), name) for name in ("one.zip", "two.zip")]
        self.manifest.write_text("".join(f"{digest}  {name}\n" for digest, name in rows), encoding="utf-8")

    def test_check_only_preflights_every_archive_without_writing(self):
        entries, errors = preflight_bundle(self.source, self.destination, self.manifest)
        self.assertEqual(len(entries), 2)
        self.assertEqual(errors, [])
        self.assertFalse(self.destination.exists())

    def test_successful_install_adds_archives_and_manifest(self):
        result = install_bundle(self.source, self.destination, self.manifest, "SHA256SUMS.txt")
        self.assertEqual((self.destination / "one.zip").read_bytes(), (self.source / "one.zip").read_bytes())
        self.assertEqual((self.destination / "two.zip").read_bytes(), (self.source / "two.zip").read_bytes())
        self.assertEqual((self.destination / "SHA256SUMS.txt").read_bytes(), self.manifest.read_bytes())
        self.assertEqual(sum(line.startswith("Added:") for line in result), 2)

    def test_missing_source_stops_before_destination_is_created(self):
        (self.source / "two.zip").unlink()
        _, errors = preflight_bundle(self.source, self.destination, self.manifest)
        self.assertTrue(any("missing archive" in error for error in errors))
        self.assertFalse(self.destination.exists())

    def test_checksum_mismatch_stops_before_any_copy(self):
        self.write_manifest([("0" * 64, "one.zip"), (sha256(self.source / "two.zip"), "two.zip")])
        with self.assertRaises(BundleError):
            install_bundle(self.source, self.destination, self.manifest)
        self.assertFalse(self.destination.exists())

    def test_invalid_zip_stops_before_any_copy(self):
        (self.source / "one.zip").write_bytes(b"not a zip")
        self.write_manifest()
        _, errors = preflight_bundle(self.source, self.destination, self.manifest)
        self.assertTrue(any("unreadable ZIP" in error for error in errors))
        self.assertFalse(self.destination.exists())

    def test_conflicting_destination_stops_before_copying_other_files(self):
        self.destination.mkdir()
        make_zip(self.destination / "one.zip", content=b"different")
        _, errors = preflight_bundle(self.source, self.destination, self.manifest)
        self.assertTrue(any("destination: checksum mismatch" in error for error in errors))
        self.assertFalse((self.destination / "two.zip").exists())

    def test_identical_destination_is_kept_and_missing_archive_is_added(self):
        self.destination.mkdir()
        existing = self.destination / "one.zip"
        existing.write_bytes((self.source / "one.zip").read_bytes())
        before = existing.stat().st_mtime_ns
        install_bundle(self.source, self.destination, self.manifest)
        self.assertEqual(existing.stat().st_mtime_ns, before)
        self.assertEqual((self.destination / "two.zip").read_bytes(), (self.source / "two.zip").read_bytes())

    def test_conflicting_destination_manifest_is_never_overwritten(self):
        self.destination.mkdir()
        target = self.destination / "SHA256SUMS.txt"
        target.write_text("different manifest\n", encoding="utf-8")
        with self.assertRaises(BundleError):
            install_bundle(self.source, self.destination, self.manifest, "SHA256SUMS.txt")
        self.assertEqual(target.read_text(encoding="utf-8"), "different manifest\n")
        self.assertFalse((self.destination / "one.zip").exists())

    def test_manifest_path_traversal_is_rejected(self):
        self.write_manifest([(sha256(self.source / "one.zip"), "../one.zip")])
        with self.assertRaises(BundleError):
            preflight_bundle(self.source, self.destination, self.manifest)
        self.assertFalse(self.destination.exists())

    def test_destination_manifest_cannot_shadow_archive_entry(self):
        with self.assertRaises(BundleError):
            install_bundle(self.source, self.destination, self.manifest, "one.zip")
        self.assertFalse(self.destination.exists())


if __name__ == "__main__":
    unittest.main()
