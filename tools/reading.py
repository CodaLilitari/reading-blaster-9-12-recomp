"""Build the native Windows Reading Blaster 9-12 runtime from the exact RB912 image."""
import argparse
import json
import re
from pathlib import Path
import struct
import subprocess
import sys

from baseline import ROOT, PIN, TARGETS, check_directory, digest, read_module, verify_tools

# Reserve distinct bases for simultaneously resident Atlas modules.
BASES = {
    "RBM.EXE": 0x28500000, "RBM.DLL": 0x10000000,
    "ATMSG32.DLL": 0x10100000, "ATMSS32.DLL": 0x10200000,
    "ATDB32.DLL": 0x10300000, "ATRES32.DLL": 0x10400000,
    "ATFIO32.DLL": 0x10500000, "PTIPS32.DLL": 0x10600000,
    "MSS32.DLL": 0x20000000,
}

PATCHES = ("01-forward-branches.patch", "02-seh3-tables.patch")
GAME = "RaveReading.exe"
FILES = json.loads((ROOT / "reading.json").read_bytes())
IMAGE = TARGETS["reading"]["image_sha256"]


def staging_directory(name):
    if name != Path(name).name or any(c in name for c in "/\\:") or name in ("", ".", ".."):
        raise ValueError("Expected a base filename")
    return "inputs" if name in BASES or name == "RBM.ICO" else "play"


def play_files():
    return [GAME, *("mapped/" + n for n in BASES),
            *(f["name"] for f in FILES if staging_directory(f["name"]) == "play")]


def stage(image, work):
    """Read known extents only. Keep the original assets separate from build products."""
    check_directory(work)
    if digest(image) != IMAGE:
        raise ValueError("Expected the RB912 edition in targets.json")
    with image.open("rb") as stream:
        for item in FILES:
            name = item["name"]
            folder = work / staging_directory(name)
            data = read_module(stream, 2352, dict(item, path=name))
            folder.mkdir(exist_ok=True, parents=True)
            with (folder / name).open("xb") as output:
                output.write(data)


def translator(kit, work):
    """Apply the two isolated x86 fixes to disposable copies of the Python tools."""
    tree = work / "translator"
    check_directory(tree)
    for part in ("pe", "disasm", "lift"):
        target = tree / "tools" / part
        target.mkdir(parents=True)
        for src in (kit / "tools" / part).glob("*.py"):
            (target / src.name).write_bytes(src.read_bytes().replace(b"\r\n", b"\n"))
    (tree / "LICENSE").write_bytes((kit / "LICENSE").read_bytes())
    for name in PATCHES:
        subprocess.run(["git", "apply", "--whitespace=error", str(ROOT / "patches" / name)],
                       cwd=tree, check=True, timeout=20)
    for test in ("test_drive32_far.py", "test_seh3_tables.py"):
        subprocess.run([sys.executable, "-B", str(tree / "tools" / "lift" / test)],
                       cwd=tree, check=True, timeout=30)
    return tree


def jump_stubs(mem, start, stop, code_end):
    """The incremental linker left one E9 rel32 stub for each public target.

    A callback can point to a stub. PCRecomp follows each jump and adds
    the required out-of-range tail targets to the dispatch table.
    """
    if not 0 <= start < stop <= code_end <= len(mem) or (stop - start) % 5:
        raise ValueError("Invalid incremental jump table extent")
    for rva in range(start, stop, 5):
        target = rva + 5 + struct.unpack_from("<i", mem, rva + 1)[0]
        if mem[rva] != 0xe9 or not stop <= target < code_end:
            raise ValueError("Invalid incremental jump target")
    return range(start, stop, 5)


def starts(pe, name=None):
    """Code entry points, data pointers, and immediates used as callbacks.

    A relocated address in .text can be a switch table or its byte index
    array. These are operands to the walk, never independent function seeds.
    """
    base = pe.OPTIONAL_HEADER.ImageBase
    mem = pe.get_memory_mapped_image()
    text = pe.sections[0]
    if text.Name.rstrip(b"\0") != b".text":
        raise ValueError("Unexpected first section")
    lo = text.VirtualAddress
    hi = lo + text.Misc_VirtualSize
    roots = {pe.OPTIONAL_HEADER.AddressOfEntryPoint}
    if name == "RBM.DLL":
        roots.update(jump_stubs(mem, lo, 0x2801, hi))

    if name == "MSS32.DLL":
        # Two sparse 128-entry mixer call tables sit in .text. Their
        # pointers are function calls, unlike switch-table jump targets.
        for offset in range(0x12590, 0x12990, 4):
            target = struct.unpack_from("<I", mem, offset)[0]
            if target:
                if not 0x12990 <= target - base < 0x13BE6:
                    raise ValueError("Unexpected Miles mixer destination")
                roots.add(target - base)
    if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
        roots.update(e.address for e in pe.DIRECTORY_ENTRY_EXPORT.symbols)
    reloc = {r.rva: struct.unpack_from("<I", mem, r.rva)[0] - base
             for block in pe.DIRECTORY_ENTRY_BASERELOC for r in block.entries if r.type == 3}
    for src, target in reloc.items():
        if not lo <= target < hi:
            continue
        if src >= hi:
            roots.add(target)
        elif src - 4 in reloc and mem[src-6:src-4] == b"\xc7\x05":
            # mov dword ptr [absolute variable], callback. Both the
            # destination and immediate are relocated, unlike a switch.
            roots.add(target)
        elif src - 4 not in reloc and src + 4 not in reloc:
            if mem[src-3:src-1] == b"\xff\x24" or mem[src-2] == 0x8a:
                continue
            if (mem[src-1] == 0x68 or 0xb8 <= mem[src-1] <= 0xbf
                    or mem[src-4:src-1] == b"\xc7\x44\x24"
                    or mem[src-7:src-4] == b"\xc7\x84\x24"
                    or any(mem[src-back] == 0xc7 for back in (2, 3, 6))):
                roots.add(target)
    return sorted(base + a for a in roots if lo <= a < hi)


def function_starts(pe, name):
    """Distinguish function pointers from exception resume labels in .rdata."""
    from disasm32 import seh_entries

    mem = pe.get_memory_mapped_image()
    base = pe.OPTIONAL_HEADER.ImageBase
    text = pe.sections[0]
    lo = base + text.VirtualAddress

    def read(address, size):
        offset = address - base
        return mem[offset:offset + size] if 0 <= offset < len(mem) else None

    resume = set()
    called = seh_entries(read, lo, lo + text.Misc_VirtualSize, resume)
    return sorted((set(starts(pe, name)) | called) - resume)


def check_literal_calls(files, entries):
    """A successful lift can still jump out of its compiled dispatch table."""
    targets = set()
    calls = re.compile(rb"RECOMP_(?:ICALL|ITAIL)\(\s*(0x[0-9a-fA-F]+)u?\s*\)")
    for path in files:
        targets.update(int(match, 16) for match in calls.findall(path.read_bytes()))
    missing = targets.difference(entries)
    if missing:
        first = ", ".join(f"0x{v:08X}" for v in sorted(missing)[:5])
        raise ValueError(f"{len(missing)} unresolved literal dispatch targets including {first}")
    return len(targets)


def write_dispatch(gen, entries):
    if len(entries) != len(set(entries)):
        raise ValueError("Overlapping module addresses")
    entries = sorted(entries)
    header = "".join(f"void sub_{a:08X}(void);\n" for a in entries)
    (gen / "recomp_funcs.h").write_text("#pragma once\n" + header, encoding="ascii")
    rows = "".join(f"    {{0x{a:08X}u, sub_{a:08X}}},\n" for a in entries)
    (gen / "dispatch.c").write_text(
        '#include "recomp_types.h"\n#include "recomp_funcs.h"\n'
        "const recomp_dispatch_entry_t recomp_dispatch_table[] = {\n" + rows + "};\n"
        f"const uint32_t recomp_dispatch_count = {len(entries)};\n", encoding="ascii")


def translate(kit, work, *, prepared=False):
    """Packaged setups use a pinned export patched and tested at packaging time."""
    import pefile
    tree = kit if prepared else translator(kit, work)
    for part in ("pe", "disasm", "lift"):
        sys.path.insert(0, str(tree / "tools" / part))
    import drive32
    from rebase import rebase

    gen = work / "gen"
    gen.mkdir()
    mapped = work / "play" / "mapped"
    mapped.mkdir()
    modules, addresses = [], []
    for name, base in BASES.items():
        img = mapped / name
        data, size, old_base = rebase(str(work / "inputs" / name), base)
        img.write_bytes(data)
        with pefile.PE(data=data) as pe:
            seeds = function_starts(pe, name)
            entry = base + pe.OPTIONAL_HEADER.AddressOfEntryPoint
        cat = gen / (name + ".json")
        cat.write_text(json.dumps({"functions": [{"address": a} for a in seeds]}))
        dest = gen / name
        if dest.exists():
            raise ValueError("Use a fresh generation directory")
        stats, entries = drive32.lift_image(str(img), str(cat), str(dest), split=125)
        if (stats["errors"] or stats["unimplemented"] or stats["no_terminator"]
                or entry not in entries or set(seeds) - set(entries)):
            raise ValueError(f"Review the generated {name} before linking")
        modules.append(dict(name=name, base=base, linked_base=old_base, size=size,
                            entry=entry, sha256=digest(img), seeds=len(seeds),
                            count=len(entries), stats=stats))
        addresses.extend(entries)
    files = (f for name in BASES for f in (gen / name).glob("recomp_[0-9]*.c"))
    checked = check_literal_calls(files, addresses)
    write_dispatch(gen, addresses)
    text = "static native32_module_t modules[] = {\n"
    for m in modules:
        text += '    {"%s", 0x%08Xu, 0},\n' % (m["name"], m["base"])
    text += "};\n#define EXE_ENTRY 0x%08Xu\n" % modules[0]["entry"]
    (gen / "modules.h").write_text(text, encoding="ascii")
    report = dict(image_sha256=IMAGE, toolkit=PIN, modules=modules, entries=len(addresses),
                  literal_targets=checked,
                  patches={name: digest(ROOT / "patches" / name) for name in PATCHES})
    (work / "translation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(f"{len(addresses)} translated entries in {len(modules)} modules, {checked} literal targets verified", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--pcrecomp", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    kit, work = args.pcrecomp.resolve(strict=True), args.out.resolve()
    try:
        verify_tools(kit)
        stage(args.image, work)
        translate(kit, work)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))


if __name__ == "__main__":
    main()
