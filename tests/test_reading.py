"""Unit tests for the linked build and playtest checks. No disc or compiler needed."""
import json
from pathlib import Path
import struct
import sys
import tempfile
from types import SimpleNamespace as NS
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from baseline import PIN, check_directory
from reading import (BASES, GAME, IMAGE, check_literal_calls, jump_stubs, play_files, stage,
                     staging_directory, starts, write_dispatch)
from smoke import bgr_top, stage_copy, validate_log
from winbuild import source_digest


class LinkedTests(unittest.TestCase):
    def setUp(self):
        self.run = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_disc_mismatch_has_no_outputs(self):
        source = self.run / "wrong.iso"
        source.write_bytes(b"other edition")
        out = self.run / "output"
        with self.assertRaisesRegex(ValueError, "RB912"):
            stage(source, out)
        self.assertFalse(out.exists())

    def test_input_and_save_boundaries(self):
        names = play_files()
        self.assertEqual(len(names), len(set(names)))
        self.assertIn(GAME, names)
        for file in ["RBM.ICO", *BASES]:
            self.assertEqual(staging_directory(file), "inputs")
            self.assertNotIn(file, names)
        self.assertIn("RBM.RES", names)
        for file in ("profile.txt", "RBMPlays/Tester.mys", "SH33W32.DLL", "RaveReading.log"):
            self.assertNotIn(file, names)
        for file in ("", "..", "../asset", r"C:\bad", r"one\two", "x:y"):
            with self.subTest(name=file), self.assertRaises(ValueError):
                staging_directory(file)
        build = dict(toolkit=PIN, image_sha256=IMAGE, stage="linked",
                     play=dict.fromkeys([*names, "../save.dat"], "wrong"))
        (self.run / "build.json").write_text(json.dumps(build))
        with self.assertRaisesRegex(ValueError, "file list"):
            stage_copy(self.run, self.run / "game")
        self.assertFalse((self.run / "game").exists())

    def test_external_output_required(self):
        (self.run / ".git").write_text("gitdir: example")
        with self.assertRaisesRegex(ValueError, "external"):
            check_directory(self.run / "build" / "out")

    def test_dispatch_is_sorted_and_unique(self):
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            write_dispatch(self.run, [0x4050, 0x4050])
        write_dispatch(self.run, [0x4050, 0x4020])
        text = (self.run / "dispatch.c").read_text()
        self.assertLess(text.index("sub_00004020"), text.index("sub_00004050"))
        self.assertIn("recomp_dispatch_count = 2", text)

    def test_start_discovery_ignores_jump_tables(self):
        base = 0x400000
        buf = bytearray(0x3000)
        pointers = {0x1010: 0x1220, 0x1030: 0x1300, 0x1050: 0x1310, 0x2200: 0x1240}
        for off, target in pointers.items():
            struct.pack_into("<I", buf, off, base + target)
        buf[0x100f] = 0x68                       # push immediate callback
        buf[0x102d:0x1030] = b"\xff\x24\x85"    # jump table operand
        buf[0x104e:0x1050] = b"\x8a\x80"         # byte index array operand
        pe = NS(OPTIONAL_HEADER=NS(ImageBase=base, AddressOfEntryPoint=0x1000),
                sections=[NS(Name=b".text", VirtualAddress=0x1000, Misc_VirtualSize=0x1000)],
                DIRECTORY_ENTRY_EXPORT=NS(symbols=[NS(address=0x1210)]),
                DIRECTORY_ENTRY_BASERELOC=[NS(entries=[NS(type=3, rva=r) for r in pointers])],
                get_memory_mapped_image=lambda: buf)
        self.assertEqual(starts(pe), [base+r for r in (0x1000, 0x1210, 0x1220, 0x1240)])

    def test_incremental_linker_stubs_are_checked(self):
        buf = bytearray(64)
        struct.pack_into("<BiBi", buf, 10, 0xe9, 9, 0xe9, 18)
        self.assertEqual(list(jump_stubs(buf, 10, 20, 64)), [10, 15])
        for lo, hi in [(10, 18), (20, 10), (0, 75), (10, 10)]:
            with self.assertRaisesRegex(ValueError, "extent"):
                jump_stubs(buf, lo, hi, 64)
        for opcode, rel in [(0xe8, 10), (0xe9, -15), (0xe9, 49)]:
            struct.pack_into("<Bi", buf, 10, opcode, rel)
            with self.assertRaisesRegex(ValueError, "target"):
                jump_stubs(buf, 10, 20, 64)

    def test_literal_calls_require_entries(self):
        unit = self.run / "unit.c"
        unit.write_bytes(b"RECOMP_ITAIL(0x10u); RECOMP_ICALL( 0x22A ); RECOMP_ICALL(eax);"
                         b"RECOMP_ITAIL(0x10u);")
        self.assertEqual(check_literal_calls([unit], [0x10, 0x22a]), 2)
        with self.assertRaisesRegex(ValueError, "0x00000010"):
            check_literal_calls([unit], [0x22a])

    def test_miles_mixer_entries_are_checked(self):
        base = 0x20000000
        buf = bytearray(0x15000)
        pe = NS(OPTIONAL_HEADER=NS(ImageBase=base, AddressOfEntryPoint=0x1000),
                sections=[NS(Name=b".text", VirtualAddress=0x1000, Misc_VirtualSize=0x14000)],
                DIRECTORY_ENTRY_BASERELOC=[], get_memory_mapped_image=lambda: buf)
        for index, target in [(0x12590, 0x12990), (0x1298c, 0x13be5)]:
            struct.pack_into("<I", buf, index, base + target)
        self.assertEqual(starts(pe, "MSS32.DLL"), [base+r for r in (0x1000, 0x12990, 0x13be5)])
        struct.pack_into("<I", buf, 0x12598, base + 0x1298c)
        with self.assertRaisesRegex(ValueError, "Miles"):
            starts(pe, "MSS32.DLL")

    def test_digest_is_ordered_and_newline_stable(self):
        a, b = self.run / "a", self.run / "b"
        a.write_bytes(b"unit A\r\n")
        b.write_bytes(b"unit B\r\n")
        expected = source_digest([a,b])
        self.assertNotEqual(expected, source_digest([b,a]))
        a.write_bytes(b"unit A\n")
        self.assertEqual(expected, source_digest([a,b]))

    def test_bgrx_frame_dimensions_and_padding(self):
        bmp = self.run / "frame.bmp"
        header = bytearray(54)
        header[:2] = b"BM"
        struct.pack_into("<IIiiHHI", header, 10, 54,40,640,-480,1,32,0)
        bmp.write_bytes(header + b"\x03\x05\x07\xff"*(640*480))
        self.assertEqual(bgr_top(bmp, 1), b"\x03\x05\x07"*640)
        for change in ("orientation", "short"):
            if change == "orientation":
                struct.pack_into("<i", header, 22, 480)
                bmp.write_bytes(header + bytes(640*480*4))
            else:
                struct.pack_into("<i", header, 22, -480)
                bmp.write_bytes(header + bytes(8))
            with self.assertRaises(ValueError):
                bgr_top(bmp, 1)

    def test_smoke_requires_execution_and_clean_exit(self):
        text = "".join(f"[data] {name} 1 code sections mapped without execute permission\n"
                       f"[bind] {va:#x}: 4 native, 0 unresolved\n"
                       for name, va in BASES.items())
        text += "".join(f"[entered] {name} start\n" for name in BASES if name != "PTIPS32.DLL")
        text += ("[event] RBM PM_Main 100720A0\n[rave] dispatch entries 14198\n"
                 "[rave] launching RBM.EXE RBM.BAP\n"
                 "[window] Reading Blaster Ages 9-12\n[input] typing test player, focus=1\n"
                 "[test] exit 00000000\n")
        self.assertFalse(validate_log(text)["pcm"])
        self.assertTrue(validate_log(text+"[wave] accepted 3072 bytes, varied before silencing\n")["pcm"])
        for bad in (text+"[test] timed interval complete", text+"[fault] failed",
                    text+"unresolved VA", text.replace("focus=1", "focus=0"),
                    text.replace("0 unresolved", "1 unresolved", 1),
                    text.replace("[entered]", "[load]", 1),
                    text.replace("00000000", "0000007C"), text.replace("PM_Main", "init")):
            with self.assertRaises(ValueError):
                validate_log(bad)
        with self.assertRaises(ValueError):
            validate_log(text, "parents")
        tips = (text.replace("[entered] RBM.DLL", "[entered] PTIPS32.DLL")
                .replace("RBM.EXE RBM.BAP", "RBM.EXE PARENT.BAP")
                .replace("Ages 9-12", "Ages 9 to 12 Parent Tips"))
        self.assertIn("PTIPS32.DLL", validate_log(tips, "parents")["modules"])


if __name__ == "__main__":
    unittest.main()
