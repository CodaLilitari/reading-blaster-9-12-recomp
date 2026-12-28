"""Synthetic media and output-safety checks. No game or translator required."""
import hashlib
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "tools"
sys.path.insert(0, str(TOOLS))
import baseline


def module(data):
    return {"lba": 1, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "path": "TEST.EXE"}


def raw_sector(payload):
    subheader = b"\x01\x02\x08\x00"
    return bytes(15) + b"\x02" + subheader * 2 + payload.ljust(2048, b"!") + bytes(280)


class MediaTests(unittest.TestCase):
    def test_read_exact_extent_in_both_layouts(self):
        first, tail = b"a" * 2048, b"tail"
        for stride, body in [(2048, first + tail + b"ignore"),
                             (2352, raw_sector(first) + raw_sector(tail))]:
            with self.subTest(stride=stride):
                image = io.BytesIO(bytes(stride) + body)
                expected = first + tail
                self.assertEqual(baseline.read_module(image, stride, module(expected)), expected)

    def test_reject_incomplete_or_wrong_mode_second_sector(self):
        expected = module(b"a" * 2048 + b"b")
        prefix = bytes(2352) + raw_sector(b"a" * 2048)
        for case in ("short", "mode1", "subheader", "form2"):
            sector = bytearray(raw_sector(b"b"))
            if case == "short":
                sector.pop()
            elif case == "mode1":
                sector[15] = 1
            elif case == "subheader":
                sector[20] ^= 1
            else:
                sector[18] = sector[22] = 0x28
            with self.subTest(case=case), self.assertRaisesRegex(ValueError, "Mode 2 Form 1"):
                baseline.read_module(io.BytesIO(prefix + sector), 2352, expected)

    def test_reject_short_extent_changed_bytes_and_unknown_layout(self):
        for payload in (b"dat", b"Data"):
            with self.subTest(payload=payload), self.assertRaisesRegex(ValueError, "TEST.EXE"):
                baseline.read_module(io.BytesIO(bytes(2048) + payload), 2048, module(b"data"))
        with self.assertRaisesRegex(ValueError, "Unknown sector layout"):
            baseline.read_module(io.BytesIO(), 2336, module(b""))


class OutputTests(unittest.TestCase):
    def setUp(self):
        temp = Path(tempfile.gettempdir()).resolve()
        if any((p / ".git").exists() for p in (temp, *temp.parents)):
            self.fail("A temporary directory outside any checkout is required")
        self.scratch = Path(self.enterContext(tempfile.TemporaryDirectory(dir=temp)))

    def test_directory_checks_do_not_create_or_overwrite(self):
        fresh = self.scratch / "fresh"
        baseline.check_directory(fresh)
        self.assertFalse(fresh.exists())
        with self.assertRaisesRegex(ValueError, "Existing runs"):
            baseline.check_directory(self.scratch)
        with self.assertRaisesRegex(ValueError, "external scratch"):
            baseline.check_directory(baseline.ROOT / "nested" / "run")
        for kind in ("file", "directory"):
            marker = self.scratch / kind / ".git"
            marker.parent.mkdir()
            marker.touch() if kind == "file" else marker.mkdir()
            with self.subTest(kind=kind), self.assertRaisesRegex(ValueError, "Git ancestor"):
                baseline.check_directory(marker.parent / "nested" / "run")

    def test_cli_rejects_wrong_image_before_tools_or_output(self):
        image = self.scratch / "wrong.bin"
        image.write_bytes(b"synthetic disc")
        out = self.scratch / "run"
        result = subprocess.run(
            [sys.executable, "-B", str(TOOLS / "baseline.py"), next(iter(baseline.TARGETS)),
             str(image), "--pcrecomp", str(self.scratch), "--out", str(out)],
            cwd=self.scratch, env={**os.environ, "PATH": ""}, timeout=10,
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        self.assertEqual(result.stderr.strip(),
                         "Image hash does not match this release. No output written.")
        self.assertEqual(result.stdout, "")
        self.assertEqual(list(self.scratch.iterdir()), [image])
        self.assertEqual(image.read_bytes(), b"synthetic disc")


if __name__ == "__main__":
    unittest.main()
