"""Check an external exports build against the recorded static baseline."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from baseline import PIN, ROOT, TARGETS, digest, inspect_code


def require_i386(file):
    with file.open("rb") as f:
        head = f.read(8)
        machine = head[6:8] if head[:4] == b"\0\0\xff\xff" else head[:2]
        if machine != b"\x4c\x01" or file.stat().st_size < 20:
            raise ValueError(f"Expected an i386 COFF object at {file}. Check the x86 toolchain.")


def checked_receipt(run):
    report = json.loads((run / "receipt.json").read_bytes())
    target = TARGETS[report["target"]]
    if (report["pcrecomp"] != PIN or report["stage"] != "static translation"
            or report["image_sha256"] != target["image_sha256"]):
        raise ValueError("Unexpected toolkit, stage or disc identity")
    for module, row in zip(target["modules"], report["modules"], strict=True):
        name = Path(module["path"]).name
        work = run / name.replace(".", "_")
        if (row["module"] != name or row["sha256"] != module["sha256"]
                or digest(work / name) != module["sha256"]):
            raise ValueError(f"Input module mismatch for {name}")
        code = inspect_code(work, int(row["entry"], 16))
        if code["generation_errors"] or any(row[k] != v for k, v in code.items()):
            raise ValueError(f"Failed or changed translation for {name}")
    return report


def summarize(run):
    import pefile

    report = checked_receipt(run)
    if report["mode"] != "exports":
        raise ValueError("The recorded baseline requires the default exports mode")
    result = {}
    for row in report["modules"]:
        name = row["module"]
        label = name.replace(".", "_")
        work = run / label
        functions = json.loads((work / "functions.json").read_bytes())
        covered = {f["address_int"] for f in functions}
        targets = {int(a, 16) for f in functions for a in f["calls_to"]}
        with pefile.PE(str(work / name)) as image:
            base = image.OPTIONAL_HEADER.ImageBase
            entry = base + image.OPTIONAL_HEADER.AddressOfEntryPoint
            exports = getattr(image, "DIRECTORY_ENTRY_EXPORT", None)
            symbols = exports.symbols if exports else []
            if (entry != int(row["entry"], 16) or any(
                    base + s.address not in covered for s in symbols)):
                raise ValueError(f"Missing PE entry or export in {name}")

        gen = work / "gen"
        objects = run / "objects" / label
        units = sorted(gen.glob("recomp_*.c"))
        expected = {unit.stem + ".obj" for unit in units}
        if (len(units) != row["chunks"] + 1
                or {p.name for p in objects.glob("*.obj")} != expected):
            raise ValueError(f"Unexpected set of objects for {name}")
        for obj in expected:
            require_i386(objects / obj)
        row["compiled_objects"] = len(expected)

        fingerprint = hashlib.sha256()
        for src in [*units, gen / "recomp_funcs.h"]:
            fingerprint.update(src.name.encode("ascii") + b"\0")
            fingerprint.update(src.read_bytes().replace(b"\r\n", b"\n") + b"\0")
        result[name] = {
            "entry": row["entry"],
            "exports": len(symbols),
            "functions": len(covered),
            "direct_targets_outside_catalog": len(targets - covered),
            "objects": len(expected),
            "generated_sha256": fingerprint.hexdigest(),
        }
    report["stage"] = "compiled objects"
    if report != json.loads((run / "objects" / "compile.json").read_bytes()):
        raise ValueError("Compile receipt differs from translation")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    expected = json.loads((ROOT / "docs" / "exports.json").read_bytes())
    for run in args.runs:
        observed = summarize(run)
        target = json.loads((run / "receipt.json").read_bytes())["target"]
        if observed != expected[target]:
            raise ValueError(f"{target} differs from the recorded baseline")
        for name, row in observed.items():
            print(f"{name} verified, {row['functions']} functions, "
                  f"{row['exports']} exports, {row['objects']} i386 objects")


if __name__ == "__main__":
    try:
        main()
    except (OSError, KeyError, ValueError) as error:
        sys.exit(str(error))
