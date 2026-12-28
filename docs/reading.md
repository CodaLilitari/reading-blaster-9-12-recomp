# Native build and validation

The input manifest [reading.json](../reading.json) gives exact disc extents
and hashes. The build fingerprints [in this folder](reading.json) cover the
rebased images, the generated C in file order and the combined dispatch
table and headers. Generated code is kept in the external run directory.

## What runs

The x86 host calls the translated Atlas entry. It binds imports across nine
modules, supplies a private file-backed Davidson registry and translates
15 SmartHeap ordinals into Windows heap operations. Atlas loads the activity
from `RBM.BAP` or the bookshelf from `PARENT.BAP`. The rebased files in
`play\mapped` supply the original data, resource sections and import layout.
The test checks that code sections are mapped without execute permission.
The Windows loader imports no retail modules directly.

| Module | Purpose | Catalog roots | Dispatch entries | Exception frames |
| --- | --- | ---: | ---: | ---: |
| RBM.EXE | Atlas engine | 1,292 | 2,194 | 7 |
| RBM.DLL | Mystery and activities | 7,494 | 8,213 | 0 |
| ATMSG32.DLL | Messages | 54 | 227 | 0 |
| ATMSS32.DLL | Atlas sound extension | 442 | 693 | 0 |
| ATDB32.DLL | Database | 375 | 499 | 0 |
| ATRES32.DLL | Resources | 2 | 39 | 0 |
| ATFIO32.DLL | File I/O | 387 | 672 | 0 |
| PTIPS32.DLL | Parent Tips | 587 | 964 | 6 |
| MSS32.DLL | Miles sound system | 285 | 697 | 0 |
| **Total** | | **10,918** | **14,198** | **13** |

The build links 123 i386 objects. The 14,198 dispatch entries include
19 alias stubs. The test launches each personality separately and checks
entry into the corresponding eight modules. All nine execute across the
two launch modes.

## Two fixes against PCRecomp

Both changes are based on [a21419f](https://github.com/sp00nznet/pcrecomp/commit/a21419f672449b719a658c2edcc6c2bac198eaab).
`tools/reading.py` copies only Python tools into a fresh external build,
applies the patches and runs both synthetic fixtures there. The runtime
sources come directly from the clean checkout. Remove the patches and
update the fingerprints when moving to a revision that incorporates fixes.

1. [Forward branches and fallthroughs](../patches/01-forward-branches.patch).
   The driver collected targets below a function, but omitted forward jumps
   beyond its 256 KiB scan. A run reaching that limit could also lose its
   continuation. The fix hands both kinds of targets back to the driver.
   The synthetic program needs seven dispatch entries. The stock driver
   found three. With the same 7,494-root RBM.DLL catalog on both sides,
   the stock build emitted 363 distinct literal targets missing from its
   dispatch table, including `0x100607EA`. The patched driver emitted zero
   missing targets. One unterminated walk also disappeared.
2. [SEH3 prologues and table boundaries](../patches/02-seh3-tables.patch).
   A CRT prologue can read the old exception-chain head before saving the
   frame pointer and load a function argument just before installing the
   new record. Some independently referenced scope tables follow one
   another without padding. The decoder now recognizes this ordering and
   bounds each table at the next known table. Multiple top-level blocks
   within a single function still work. Resume labels stay with their
   enclosing function. Separate filters and cleanup routines remain callable.

`check_literal_calls` checks the 3,297 distinct numeric `RECOMP_ICALL` and
`RECOMP_ITAIL` targets across the final build. It cannot establish coverage
of every indirect destination chosen during play.

## Game-specific work

The catalog seeds include the incremental linker's 1,229 jump stubs,
relocated callbacks and the nonempty entries of the two Miles mixer tables.
The host supplies the installed extension settings in memory, uses relative
paths to fit Atlas's 64-byte buffers and puts save files under `RBMPlays`.
It keeps mixer operations local and declines external program launches.
The pinned toolkit already provides the Miles thread handling.

## Playthrough checks

`-SmokeTest` launches a separate copy of the 14 files from `build.json`
on a private Windows desktop. It verifies the copy by hash and takes
640 × 480 client frames only from its own game process.

* Create Tester, start a new mystery, skip the introduction, enter the
  foyer, and save with the game's own dialog.
* Load the saved mystery, visit the dining room through the PDA, open
  the candles activity, and move an invitation into an envelope. Decline
  to save and compare the old save byte for byte.
* Launch Parent Tips, open a book, return to the shelf and exit.

The pass criteria include normal exits without a harness timeout, zero
unresolved imports, entry into the expected modules, and selected rectangles
matching the disc's uncompressed 8-bit BMP backgrounds. The frame hashes use
top-down BGR triples. Slots 1342, 340, 375, 626 and 567 come from `RBM.RES`.
Slots 239 and 241 come from `PARENT.RES`. The test copy measures varied PCM
buffers before silencing them for submission. It leaves system volume alone.
`result.json` records the frames and whether PCM was observed.

One additional local playthrough completed the four-invitation sequence,
earned an evidence item, saved again, and found that item in the PDA after
relaunch. The prompts and evidence can vary. The scripted smoke test checks
an invitation move without assuming a fixed answer.

The tests cover specific routes on Windows. They do not compare a full
playthrough to a retail Windows 95 installation. Audible playback, print
output, all puzzles and the ending still need human verification.
