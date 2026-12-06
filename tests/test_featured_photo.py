import ast
import html
import json
import re
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class FeaturedPhotoTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'data').mkdir()
        (self.root / 'assets/editorial').mkdir(parents=True)
        self.image = dict(path='/assets/editorial/example.jpg', alt='A & B', credit='Example', license='CC BY', source_url='https://example.org/photo', license_url='https://example.org/license')
        (self.root / self.image['path'].lstrip('/')).write_bytes(b'fixture')
        tree = ast.parse((ROOT / 'scripts/install_homepage_v2.py').read_text())
        funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name in ('e', 'featured_photo')]
        ns = dict(root=self.root, html=html, json=json, re=re)
        exec(compile(ast.Module(body=funcs, type_ignores=[]), '<renderer>', 'exec'), ns)
        self.render = ns['featured_photo']

    def registry(self, images):
        (self.root / 'data/featured_images.json').write_text(json.dumps(dict(images=images)))

    def test_matching_photo_and_attribution(self):
        self.registry({'one': self.image})
        result = self.render('one')
        self.assertIn('A &amp; B', result)
        self.assertIn(self.image['license_url'], result)
        self.assertIn(self.image['path'], result)
        self.assertEqual(self.render('two'), '')

    def test_missing_file(self):
        self.registry({'one': self.image})
        (self.root / self.image['path'].lstrip('/')).unlink()
        self.assertEqual(self.render('one'), '')

    def test_incomplete_rights(self):
        for key in ('alt', 'credit', 'license', 'source_url', 'license_url'):
            with self.subTest(key=key):
                self.registry({'one': {k:v for k,v in self.image.items() if k != key}})
                self.assertEqual(self.render('one'), '')

    def test_external_or_traversal_path(self):
        for path in ('https://example.org/photo.jpg', '/assets/editorial/../example.jpg'):
            self.registry({'one': dict(self.image, path=path)})
            self.assertEqual(self.render('one'), '')

    def test_missing_or_invalid_registry(self):
        self.assertEqual(self.render('one'), '')
        (self.root / 'data/featured_images.json').write_text('{')
        self.assertEqual(self.render('one'), '')
