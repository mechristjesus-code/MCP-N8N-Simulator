import pathlib
import unittest
ROOT = pathlib.Path(__file__).resolve().parents[1]
class ReleaseContractTests(unittest.TestCase):
    def test_metadata(self):
        self.assertTrue((ROOT / 'VERSION').is_file())
        self.assertTrue((ROOT / 'docs' / 'COMPATIBILITY.md').is_file())
    def test_no_parity_overclaim(self):
        readme = (ROOT / 'README.md').read_text()
        self.assertIn('not full n8n feature parity', readme)
        matrix = (ROOT / 'docs' / 'COMPATIBILITY.md').read_text()
        self.assertIn('Not implemented', matrix)
    def test_installer_stays_local(self):
        self.assertIn('No remote services', (ROOT / 'install.sh').read_text())
if __name__ == '__main__': unittest.main()
