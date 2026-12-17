import json
from pathlib import Path
import struct
import tempfile
import unittest
from catalog import objects, read_projects


class CatalogTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "123"
        self.root.mkdir()
        self.meta = self.root / "project.json"

    def test_packed(self):
        payload = json.dumps(
            {"objects": [{"id": 42, "name": "Clock", "text": {}}]}
        ).encode()
        raw = struct.pack(
            "<I8sII10sII", 8, b"PKGV0023", 1, 10, b"scene.json", 0, len(payload)
        )
        (self.root / "scene.pkg").write_bytes(raw + payload)
        self.meta.write_text('{"type":"scene","file":"scene.json"}')
        self.assertEqual(objects(self.root), [(42, "Clock")])
        self.assertEqual(len(list(read_projects([self.base, self.base]))), 1)

    def test_escape_and_invalid(self):
        (self.base / "outside").write_text("no")
        for value in (
            '{"type":"web","file":"../outside"}',
            "{",
            '{"type":"application","file":"project.json"}',
        ):
            self.meta.write_text(value)
            self.assertEqual(list(read_projects([self.base])), [])

    def test_plain(self):
        (self.root / "scene.json").write_text(
            '{"objects":[{"id":3,"image":"x"},{"id":5}]}'
        )
        self.assertEqual(objects(self.root), [(3, "3")])
