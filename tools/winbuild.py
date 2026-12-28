"""Serial x86 MSVC build of Reading Blaster 9-12, generated C and pinned PCRecomp runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from baseline import ROOT, PIN, check_directory, digest, require_external, verify_tools
from reading import BASES, FILES, GAME, IMAGE, PATCHES, play_files, staging_directory
from verify import require_i386


def source_digest(files):
    h = hashlib.sha256()
    for i, file in enumerate(files):
        if i:
            h.update(b"\n")
        h.update(file.read_bytes().replace(b"\r\n", b"\n"))
    return h.hexdigest()


def check_translation(work, report):
    original = json.loads((ROOT / "docs" / "reading.json").read_bytes())
    gen = work / "gen"
    index = [gen / f for f in ("dispatch.c", "modules.h", "recomp_funcs.h")]
    if source_digest(index) != original["index_sha256"]:
        raise ValueError("Dispatch or combined headers differ from the recorded build")
    if report.get("patches") != {p: digest(ROOT / "patches" / p) for p in PATCHES}:
        raise ValueError("Unexpected PCRecomp fixes")
    if report["toolkit"] != PIN or report["image_sha256"] != IMAGE:
        raise ValueError("Unrecognized translation")
    if [m["name"] for m in report["modules"]] != list(BASES):
        raise ValueError("Unexpected modules or load order")
    if report.get("literal_targets") != 3297:
        raise ValueError("Unexpected literal dispatch coverage")
    if report["entries"] != sum(m["count"] for m in report["modules"]):
        raise ValueError("Inconsistent dispatch count")
    units = {}
    for m in report["modules"]:
        name, stats = m["name"], m["stats"]
        files = sorted((gen / name).glob("recomp_[0-9]*.c"))
        info = dict(base=hex(m["base"]), seeds=m["seeds"], count=m["count"],
                    lifted=stats["lifted"], files=len(files), sha256=m["sha256"],
                    source_sha256=source_digest(files))
        if (info != original["modules"][name] or m["base"] != BASES[name] or
                digest(work / "play" / "mapped" / name) != m["sha256"] or
                stats["files"] != len(files) or stats["unimplemented"] or
                stats["errors"] or stats["no_terminator"] or
                stats["lifted"] + stats["alias_stubs"] != m["count"]):
            raise ValueError(f"Translation differs for {name}")
        units[name] = files
    for item in FILES:
        name = item["name"]
        if digest(work / staging_directory(name) / name) != item["sha256"]:
            raise ValueError(f"Incorrect disc file {name}")
    return units


def verify_binary(exe):
    import pefile
    # The generated executable has a large relocation directory. Inspect
    # only the two directories used by this check, including in smoke tests.
    with pefile.PE(str(exe), fast_load=True) as pe:
        pe.parse_data_directories(directories=[
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_IMPORT"],
            pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"],
        ])
        if (pe.FILE_HEADER.Machine != 0x14c or pe.OPTIONAL_HEADER.Magic != 0x10b
                or pe.OPTIONAL_HEADER.Subsystem != 2):
            raise ValueError("Expected an x86 Windows GUI program")
        imported = [imp.dll.decode("ascii").upper() for imp in pe.DIRECTORY_ENTRY_IMPORT]
        if set(imported).intersection([*BASES, "SH33W32.DLL"]):
            raise ValueError("The launcher directly imports a game module")
        if not any(e.id == 14 for e in pe.DIRECTORY_ENTRY_RESOURCE.entries):
            raise ValueError("Missing program icon")
        return imported


def write_receipt(work, report, objects):
    folder = work / "play"
    result = dict(stage="linked", toolkit=PIN, patches=report["patches"], image_sha256=IMAGE, objects=len(objects),
                  entries=report["entries"], literal_targets=report["literal_targets"],
                  imports=verify_binary(folder / GAME),
                  play={name: digest(folder / name) for name in play_files()})
    (work / "build.json").write_text(json.dumps(result, indent=2) + "\n", encoding="ascii")


def compile_game(work, kit, host_only=False):
    for folder in ("gen", "obj", "inputs", "play", "play/mapped"):
        require_external(work / folder)
    report = json.loads((work / "translation.json").read_bytes())
    generated = check_translation(work, report)
    gen = work / "gen"
    build = work / "obj"
    if not host_only:
        check_directory(build)
        build.mkdir()
    runtime = kit / "runtime"
    native, recomp = runtime / "native32", runtime / "recomp32"
    cl = ["cl.exe", "/nologo", "/MT", "/c", "/W1", "/bigobj", "/Od", "/Z7",
          "/DRECOMP_TRACE", "/DRECOMP_FLAT_MEMORY", "/TC",
          "/I" + str(native), "/I" + str(recomp), "/I" + str(gen)]
    units = {"runtime": [native / "modules32.c",
                         recomp / "image_loader.c", recomp / "recomp_trace.c",
                         gen / "dispatch.c"]}
    units.update(generated)
    units["host"] = [ROOT / "win32" / "host.c", ROOT / "win32" / "atlas.c"]
    objects = []
    for group, sources in units.items():
        folder = build / group
        if group == "host" or not host_only:
            folder.mkdir(exist_ok=True)
            print("Compiling", group, flush=True)
            with (folder / "cl.log").open("wb") as log:
                result = subprocess.run([*cl, *map(str, sources)], cwd=folder, stdout=log,
                                        stderr=subprocess.STDOUT, timeout=240)
            if result.returncode:
                raise ValueError(f"Compilation failed. See {folder / 'cl.log'}")
        for src in sources:
            obj = folder / (src.stem + ".obj")
            require_i386(obj)
            objects.append(obj)
    exe = work / "play" / GAME
    (build / "game.rc").write_text('1 ICON "../inputs/RBM.ICO"\n', encoding="ascii")
    subprocess.run(["rc.exe", "/nologo", "game.rc"], cwd=build, check=True, timeout=30)
    subprocess.run(["link.exe", "/NOLOGO", "/DEBUG:FULL", "/INCREMENTAL:NO", "/MACHINE:X86",
                    "/SUBSYSTEM:WINDOWS", "/ENTRY:mainCRTStartup", "/PDBALTPATH:%_PDB%",
                    "/BASE:0x58000000", "/DYNAMICBASE", "/NXCOMPAT", "/STACK:262144",
                    "/PDB:" + str(build / "RaveReading.pdb"),
                    "/MAP:game.map", "/OUT:" + str(exe), "game.res", *map(str, objects),
                    "user32.lib", "advapi32.lib", "gdi32.lib", "winmm.lib", "shell32.lib",
                    "ole32.lib", "comdlg32.lib", "version.lib"], cwd=build, check=True, timeout=120)
    write_receipt(work, report, objects)
    print("Linked", len(objects), "objects into", exe)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("--pcrecomp", type=Path, required=True)
    parser.add_argument("--host-only", action="store_true")
    args = parser.parse_args()
    try:
        kit = args.pcrecomp.resolve(strict=True)
        verify_tools(kit)
        compile_game(args.work.resolve(strict=True), kit, args.host_only)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
