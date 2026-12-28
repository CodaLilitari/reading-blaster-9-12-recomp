"""Reproduce the static PCRecomp baseline from a local Windows disc image."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
PIN = "a21419f672449b719a658c2edcc6c2bac198eaab"
TARGETS = json.loads((ROOT / "targets.json").read_text(encoding="utf-8"))


def digest(file):
    with file.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_tools(tree):
    def git(*args):
        return subprocess.check_output(
            ["git", "--no-optional-locks", *args], cwd=tree, text=True, timeout=10
        ).strip()
    if git("rev-parse", "HEAD") != PIN:
        raise ValueError(f"Expected a separate pcrecomp checkout at {PIN}")
    if git("status", "--porcelain", "--untracked-files=normal", "--",
           "tools", "runtime/recomp32", "runtime/native32"):
        raise ValueError("Local modifications to the translator or runtime. Use a clean checkout.")


def require_external(folder):
    folder = folder.resolve()
    if any((p / ".git").exists() or p == ROOT for p in (folder, *folder.parents)):
        raise ValueError("Use external scratch space with no Git ancestor")


def check_directory(folder):
    require_external(folder)
    if folder.exists():
        raise ValueError("Choose a new run directory. Existing runs are preserved.")


def read_module(stream, sector_bytes, module):
    """Read a known extent only after the complete image has been identified."""
    stream.seek(module["lba"] * sector_bytes)
    n = module["size"]
    if sector_bytes == 2048:
        b = stream.read(n)
    elif sector_bytes == 2352:
        raw = bytearray()
        while len(raw) < n:
            sector = stream.read(2352)
            if (len(sector) != 2352 or sector[15] != 2 or
                    sector[16:20] != sector[20:24] or sector[18] & 0x20):
                raise ValueError("Expected a complete Mode 2 Form 1 sector")
            raw.extend(sector[24:2072])
        b = raw[:n]
    else:
        raise ValueError("Unknown sector layout")
    if len(b) != n or hashlib.sha256(b).hexdigest() != module["sha256"]:
        raise ValueError(f"Unexpected bytes in {module['path']}")
    return b


def inspect_code(work, entry):
    """Validate the catalog against dispatch and fingerprint generated C in file order."""
    import re

    gen = work / "gen"
    functions = json.loads((work / "functions.json").read_bytes())
    files = sorted(gen.glob("recomp_[0-9]*.c"))
    if not functions or not files:
        raise ValueError(f"No code generated in {work}")
    joined = b"\n".join(f.read_bytes() for f in files)
    dispatch = (gen / "recomp_dispatch.c").read_bytes()
    pairs = re.findall(rb"\{\s*0x([0-9A-Fa-f]+)u,\s*(\w+)\s*\}", dispatch)
    mapped = [(int(addr, 16), name.decode("ascii")) for addr, name in pairs]
    known = [(fn["address_int"], fn["name"]) for fn in functions]
    addresses = {addr for addr, _ in known}
    if entry not in addresses or len(addresses) != len(known) or known != mapped:
        raise ValueError(f"Missing entry or inconsistent dispatch in {work}")
    return {
        "catalogued": len(functions),
        "dispatch": len(mapped),
        "generation_errors": joined.count(b"ERROR lifting") + joined.count(b"UNIMPLEMENTED:"),
        "chunks": len(files),
        "source_sha256": hashlib.sha256(joined.replace(b"\r\n", b"\n")).hexdigest(),
    }


def lift(tree, dest, module, data, mode):
    import pefile
    image = pefile.PE(data=bytes(data), fast_load=True)
    if image.FILE_HEADER.Machine != 0x14c or image.OPTIONAL_HEADER.Magic != 0x10b:
        raise ValueError("Expected i386 PE32")
    image.parse_data_directories(directories=[
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
        pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_EXPORT"],
    ])
    entry = image.OPTIONAL_HEADER.ImageBase + image.OPTIONAL_HEADER.AddressOfEntryPoint
    name = Path(module["path"]).name
    work = dest / name.replace(".", "_")
    work.mkdir()
    source = work / name
    source.write_bytes(data)
    gen = work / "gen"
    cat = work / "functions.json"
    cmd = [sys.executable, "-B", "-u", str(ROOT / "tools" / "translate.py"),
           str(source), str(gen), str(cat), mode]
    with (work / "translator.log").open("wb") as log:
        subprocess.run(cmd, cwd=tree, env={**os.environ, "PYTHONUTF8": "1"},
                       stdout=log, stderr=subprocess.STDOUT,
                       timeout=40 if mode == "entry" else 240, check=True)
    imports = {m.dll.decode("ascii", "replace"): len(m.imports)
               for m in getattr(image, "DIRECTORY_ENTRY_IMPORT", [])}
    return {
        "module": name, "sha256": module["sha256"], "entry": f"0x{entry:08x}",
        "imports": imports, **inspect_code(work, entry),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=TARGETS)
    parser.add_argument("image", type=Path)
    parser.add_argument("--mode", choices=["entry", "startup", "exports"], default="exports")
    parser.add_argument("--pcrecomp", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="Fresh external directory")
    args = parser.parse_args()
    run = args.out.resolve()
    tree = args.pcrecomp.resolve(strict=True)
    check_directory(run)
    target = TARGETS[args.target]
    if digest(args.image) != target["image_sha256"]:
        raise ValueError("Image hash does not match this release. No output written.")
    verify_tools(tree)
    with args.image.open("rb") as f:
        images = [read_module(f, target["sector_bytes"], m) for m in target["modules"]]
    run.mkdir(parents=True)
    report = {"target": args.target, "pcrecomp": PIN, "image_sha256": target["image_sha256"],
              "stage": "static translation", "mode": args.mode, "modules": []}
    for m, data in zip(target["modules"],images):
        result = lift(tree, run, m, data, args.mode)
        report["modules"].append(result)
        print(result["module"], result["catalogued"], "functions,",
              result["generation_errors"], "translator errors", flush=True)
    (run / "receipt.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    if any(m["generation_errors"] for m in report["modules"]):
        raise ValueError("Translator emitted failure markers. See the external generated files.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
