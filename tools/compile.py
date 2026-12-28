"""Compile translated C objects serially in a new scratch folder. No linking."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

from baseline import check_directory, verify_tools
from verify import checked_receipt, require_i386


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--pcrecomp", type=Path, required=True)
    args = parser.parse_args()
    tree = args.pcrecomp.resolve(strict=True)
    run = args.run.resolve(strict=True)
    out = run / "objects"
    check_directory(out)
    receipt = checked_receipt(run)
    verify_tools(tree)
    out.mkdir()
    for record in receipt["modules"]:
        label = record["module"].replace(".", "_")
        gen = run / label / "gen"
        sources = sorted(gen.glob("recomp_*.c"))
        if len(sources) != record["chunks"] + 1:
            raise ValueError("Unexpected source count")
        build = out / label
        build.mkdir()
        cmd = ["cl.exe", "/nologo", "/c", "/TC", "/Od", "/W1", "/bigobj",
               "/I" + str(tree / "runtime" / "recomp32"),
               "/FI" + str(gen / "recomp_funcs.h"), *[str(f) for f in sources]]
        with (build / "compile.log").open("wb") as log:
            ret = subprocess.run(cmd, cwd=build, stdout=log, stderr=subprocess.STDOUT,
                                 timeout=180)
        if ret.returncode:
            sys.exit(f"Compiler failed. See {build / 'compile.log'}")
        objects = [build / (f.stem + ".obj") for f in sources]
        for obj in objects:
            require_i386(obj)
        record["compiled_objects"] = len(objects)
        print(label, len(objects), "x86 objects")
    receipt["stage"] = "compiled objects"
    (out / "compile.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
