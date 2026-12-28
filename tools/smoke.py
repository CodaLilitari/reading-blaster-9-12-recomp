"""Run the linked game on an unshown desktop using fresh, disposable saves."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import uuid

from baseline import PIN, ROOT, check_directory, digest, require_external
from reading import BASES, GAME, IMAGE, play_files
from winbuild import verify_binary


# The .RES slot, pixel bounds (right and bottom excluded), and SHA-256
# of top-down BGR triples from the original 8-bit background. Each
# rectangle avoids animated objects. The final two are in PARENT.RES.
SCENES = {
    "gate": (1342, (0, 414, 640, 480), "d26705cd373b6653bbd54d4c02ba0e19247404ee365e51d77261f1464bfee391"),
    "porch": (340, (0, 0, 458, 126), "cb34eeb0e3ec1fd468ca1924de9bb7f65f910bf478d6467032e745346f245992"),
    "foyer": (375, (385, 162, 636, 440), "02453b7f4fd99671241ab5ef5d45f4359eba8dbf734f4390948ab68480a5af2a"),
    "dining": (626, (110, 342, 610, 445), "549ea40f9f11b9f0b69118847ed707533ba00af5fb38bb5a66ef0579b3f5aeb0"),
    "puzzle": (567, (59, 429, 595, 480), "31381eaa985e92d530659df839ed20f67e19399672cc9122b319465b87a8f284"),
    "shelf": (239, (0, 0, 640, 400), "634e0354a442acd2bb0ce045a22a93e806ffe03282a5495e7e3f48c68aa31ef7"),
    "book": (241, (0, 396, 518, 480), "c4e2e9db9225a1299700522c691555411ec0b985fae2c158a87d67ee2ced7ada"),
}


def bgr_top(frame, rows):
    """Read a top-down BGRX capture created by tests/desktop.c."""
    with frame.open("rb") as stream:
        head = stream.read(54)
        if (len(head) != 54 or head[:2] != b"BM" or
                struct.unpack_from("<IIiiHHI", head, 10) != (54, 40, 640, -480, 1, 32, 0)
                or frame.stat().st_size != 54 + 640*480*4):
            raise ValueError(f"Expected a complete 640x480 BGRX client frame: {frame.name}")
        pixels = bytearray(stream.read(rows*640*4))
    del pixels[3::4]
    return pixels


def region(frame, rect):
    left, top, right, bottom = rect
    pixels = bgr_top(frame, bottom)
    return b"".join(pixels[(y * 640 + left)*3:(y * 640 + right)*3]
                    for y in range(top, bottom))


def find_scene(folder, name, first, last):
    slot, rect, expected = SCENES[name]
    for number in range(first, last+1):
        for frame in folder.glob(f"{number:03d}-*.bmp"):
            pixels = region(frame, rect)
            if hashlib.sha256(pixels).hexdigest() == expected:
                return dict(scene=name, slot=slot, frame=frame.name, pixels=len(pixels)//3)
    raise ValueError(f"Missing {name} in frames {first}..{last} under {folder}")


def validate_log(text, case="mission"):
    data = set(re.findall(r"\[data\] (\S+) [1-9]\d* code sections mapped without execute permission", text))
    entered = set(re.findall(r"\[entered\] (\S+) ", text))
    bound = re.findall(r"\[bind\] (0x[0-9a-fA-F]+): .*, (\d+) unresolved", text)
    parents = case == "parents"
    expected = set(BASES) - {"RBM.DLL" if parents else "PTIPS32.DLL"}
    if (data != set(BASES) or entered != expected or len(bound) != len(BASES) or
            {int(base, 16) for base, _ in bound} != set(BASES.values()) or
            any(int(n) for _, n in bound)):
        raise ValueError("Unexpected modules, page permissions or import resolution")
    required = ["[rave] dispatch entries 14198", "[test] exit 00000000"]
    if parents:
        required += ["[rave] launching RBM.EXE PARENT.BAP", "Reading Blaster Ages 9 to 12 Parent Tips"]
    else:
        required += ["[rave] launching RBM.EXE RBM.BAP", "[event] RBM PM_Main 100720A0",
                     "Reading Blaster Ages 9-12"]
    if case == "mission":
        required.append("[input] typing test player, focus=1")
    errors = ("[fault]", "[test] timed", "[test] closing", "unresolved VA", "UNIMPLEMENTED",
              "[redirect] table full", "[rave] startup", "[wave] write failed")
    missing = [s for s in required if s not in text]
    if missing or any(s in text for s in errors):
        raise ValueError(f"Missing events {missing} or runtime errors in {case}")
    return dict(modules=sorted(entered), unresolved=0,
                pcm="[wave] accepted" in text and "varied before silencing" in text)


def stage_copy(build, dest):
    """Only the files in a build receipt may be copied. Never take user saves."""
    require_external(build)
    check_directory(dest)
    receipt = json.loads((build / "build.json").read_bytes())
    if (receipt["toolkit"] != PIN or receipt["image_sha256"] != IMAGE or
            receipt["stage"] != "linked" or set(receipt["play"]) != set(play_files())):
        raise ValueError("Unexpected linked build or play file list")
    play = build / "play"
    for name, sha in receipt["play"].items():
        source = play / name
        if not source.resolve().is_relative_to(play.resolve()) or digest(source) != sha:
            raise ValueError(f"Changed or redirected play file {name}")
    verify_binary(play / GAME)
    dest.mkdir(parents=True)
    (dest / "mapped").mkdir()
    for name, sha in receipt["play"].items():
        shutil.copyfile(play / name, dest / name)
        if digest(dest / name) != sha:
            raise ValueError(f"Copy differs for {name}")
    return receipt["play"][GAME]


def run_case(dest, name, script, limit, probes):
    folder = dest / name
    folder.mkdir()
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("RAVE_", "PCRECOMP_"))}
    env.update(RAVE_CAPTURE_DIR=str(folder), RAVE_CLICK="1", RAVE_SCRIPT=script, RAVE_CAPTURE_EVERY="2")
    if name == "mission":
        env["RAVE_SIGNIN"] = "1"
    if name == "parents":
        env["RAVE_PARENTS"] = "1"
    log = folder / "trace.log"
    print("Testing", name, flush=True)
    with log.open("wb") as out:
        ret = subprocess.run([dest / "testrun.exe", str(limit)], cwd=dest / "game",
                             env=env, stdout=out, stderr=subprocess.STDOUT, timeout=limit/1000+12)
    if ret.returncode:
        raise ValueError(f"Game test returned {ret.returncode}. See {log}")
    text = log.read_text(encoding="ascii", errors="replace")
    checks = validate_log(text, name)
    frames = [find_scene(folder, *probe) for probe in probes]
    return dict(name=name, checks=checks, frames=frames, exit=ret.returncode)


def smoke(build):
    require_external(build)
    dest = build / ("smoke-" + uuid.uuid4().hex[:10])
    check_directory(dest)
    game = dest / "game"
    print("Smoke results", dest, flush=True)
    exe_hash = stage_copy(build, game)
    (game / ".disposable-test").touch()
    subprocess.run(["cl.exe", "/nologo", "/W3", "/MT", "/O1", str(ROOT / "tests" / "desktop.c"),
                    "user32.lib", "gdi32.lib", "/Fe:testrun.exe"], cwd=dest, check=True, timeout=60)

    # One sample per second. A 901 command posts a virtual key, others
    # click the client area. Let narration finish before using the PDA
    # and wait for the game to accept its own exit prompt.
    mission = run_case(dest, "mission",
        "8,320,144;11,412,266;15,310,297;19,901,32;36,320,217;48,250,225;"
        "91,901,27;97,254,236;102,254,236;106,254,236;110,254,236", 116000,
        [("gate", 1, 3), ("porch", 22, 34), ("foyer", 46, 78)])
    save = game / "RBMPlays" / "Tester.mys"
    index = save.with_name("RBMPlays.rmy")
    if not index.stat().st_size or save.stat().st_size <= 508:
        raise ValueError("New player has no saved mystery")
    mission["save_sha256"] = digest(save)

    restore = run_case(dest, "restore",
        "7,307,204;9,413,266;12,272,164;14,276,266;16,310,297;21,901,32;"
        "26,25,443;28,176,166;32,478,144;56,94,52;58,100,169;"
        "64,901,27;70,364,235;74,364,235;78,364,235;82,364,235", 88000,
        [("foyer", 18, 25), ("dining", 29, 32), ("puzzle", 44, 54), ("puzzle", 60, 63)])
    before, after = [dest / "restore" / f["frame"] for f in restore["frames"][-2:]]
    for rect in ((45, 24, 144, 74), (55, 160, 153, 203)):
        a, b = region(before, rect), region(after, rect)
        if sum(x != y for x, y in zip(a, b)) < 1000:
            raise ValueError("The invitation did not move from the top row into envelope one")
    if digest(save) != mission["save_sha256"]:
        raise ValueError("Quit without saving changed the existing mystery")
    restore["invitation_moved"] = True
    restore["save_preserved"] = True

    parents = run_case(dest, "parents", "6,614,415;9,62,431;12,62,431", 17000,
                       [("shelf", 1, 3), ("book", 4, 6), ("shelf", 7, 9)])
    cases = [mission, restore, parents]
    result = dict(exe_sha256=exe_hash, cases=cases,
                  audio_observed=all(c["checks"]["pcm"] for c in [mission, restore]))
    (dest / "result.json").write_text(json.dumps(result, indent=2)+"\n", encoding="ascii")
    print("Passed mystery, restore, invitation and Parent Tips. PCM observed:", result["audio_observed"])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build", type=Path)
    args = parser.parse_args()
    try:
        smoke(args.build.resolve(strict=True))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
