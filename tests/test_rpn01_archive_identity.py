import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import json

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class ArchiveIdentityTest(unittest.TestCase):
    def test_archive_and_sitemap(self):
        archive = load("build_archive")
        sitemap = load("build_sitemaps")
        owner, alias = "55c0ec1e758b", "97a831584464"
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            manifest = root / "data/published_timelines.json"
            manifest.write_text('{"ids":[]}')
            for sid in (owner, alias):
                page = root / "stories" / sid / "index.html"
                page.parent.mkdir(parents=True)
                page.write_text(f'<link rel="canonical" href="{archive.BASE}/stories/{sid}/"><main><h1>Same timeline</h1><p id="old-anchor">History</p></main>')
            with patch.multiple(archive, STORIES=root/"stories", MANIFEST=manifest, OUT=root/"archive/index.html", INDEX=root/"data/archive_index.json"):
                archive.main()
                archive.main()
            old = (root/"stories"/alias/"index.html").read_text()
            self.assertIn(f'rel="canonical" href="{archive.BASE}/stories/{owner}/"', old)
            self.assertIn('id="old-anchor"', old)
            self.assertEqual(old.count('class="canonical-archive-notice"'), 1)
            index = json.loads((root/"data/archive_index.json").read_text())
            self.assertEqual([x["id"] for x in index["timelines"]], [owner])
            with patch.object(sitemap, "ROOT", root):
                sitemap.write_standard()
            xml = (root/"sitemap.xml").read_text()
            self.assertIn(f"/stories/{owner}/", xml)
            self.assertNotIn(f"/stories/{alias}/", xml)

if __name__ == "__main__":
    unittest.main()
