"""Exercise the catalog, dispatch and object checks without game data."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from baseline import inspect_code
from verify import require_i386


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))
        gen = self.run / "gen"
        gen.mkdir()
        self.dispatch = gen / "recomp_dispatch.c"
        self.dispatch.write_bytes(b"{ 0x00001000u, demo },\n")
        self.source = gen / "recomp_0000.c"
        self.source.write_bytes(b"void demo(void) {}\n")
        (self.run / "functions.json").write_text(
            json.dumps([{"name": "demo", "address_int": 4096}]), encoding="utf-8"
        )

    def test_consistent_catalog_and_line_endings(self):
        original = inspect_code(self.run, 4096)
        self.assertEqual(original["dispatch"], 1)
        self.assertEqual(original["generation_errors"], 0)
        self.source.write_bytes(b"void demo(void) {}\r\n")
        self.assertEqual(inspect_code(self.run, 4096), original)
        self.source.write_bytes(b"/* ERROR lifting */\n/* UNIMPLEMENTED: op */\n")
        changed = inspect_code(self.run, 4096)
        self.assertEqual(changed["generation_errors"], 2)
        self.assertNotEqual(changed["source_sha256"], original["source_sha256"])

    def test_reject_wrong_entry_name_address_or_duplicate(self):
        with self.assertRaises(ValueError):
            inspect_code(self.run, 4097)
        for body in [b"{ 0x1000u, typo }", b"{ 0x1001u, demo }",
                     self.dispatch.read_bytes() * 2]:
            with self.subTest(body=body), self.assertRaises(ValueError):
                self.dispatch.write_bytes(body)
                inspect_code(self.run, 4096)

    def test_check_i386_in_regular_and_big_object_headers(self):
        obj = self.run / "demo.obj"
        big = b"\0\0\xff\xff\x02\0"
        for prefix in [b"", big]:
            obj.write_bytes(prefix + b"\x4c\x01" + bytes(54))
            require_i386(obj)
            obj.write_bytes(prefix + b"\x64\x86" + bytes(54))
            with self.assertRaises(ValueError):
                require_i386(obj)
        obj.write_bytes(b"\x4c\x01")
        with self.assertRaises(ValueError):
            require_i386(obj)


if __name__ == "__main__":
    unittest.main()
