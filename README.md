# Reading Blaster Ages 9–12

Follow Rave through the mansion, find clues and solve the reading puzzles. This launcher builds **Reading Blaster Ages 9–12** and its separate **Parent Tips** bookshelf from your CD image.

**[Download the Windows x64 launcher](https://github.com/CodaLilitari/reading-blaster-9-12-recomp/releases/download/v0.1.0/ReadingBlaster912-Windows-x64.zip)** · [Release notes](https://github.com/CodaLilitari/reading-blaster-9-12-recomp/releases/tag/v0.1.0) · [SHA-256](https://github.com/CodaLilitari/reading-blaster-9-12-recomp/releases/download/v0.1.0/SHA256SUMS.txt) · [Setup and saves](docs/launcher.md)

## Play from your own disc

You need the **RB912 English 1.0.2c** BIN or its original single-track CUE. The ZIP includes the offline build tools. The game comes from your disc.

1. Extract the ZIP on **Windows 10 or 11 x64** with .NET Framework 4.8. Leave **1 GiB free** for setup.
2. Open **ReadingBlaster912.exe**. Browse to your image or drop it on the window. Choose **Set up and play**.
3. Next time, open the same launcher and click **Play**. You can put the image away.

| One-time setup | Next launch with optional enhancements |
| --- | --- |
| ![The Reading Blaster Ages 9–12 launcher waiting for your disc](docs/screenshots/setup.png) | ![Installed game with the reading lens, brighter shadows and Clear speech selected](docs/screenshots/ready.png) |

**Original** starts with the original palette and sound. **Enhanced** adds brighter shadows, a 2× reading lens while you hold **Ctrl**, and Clear speech. Choose 3× or Night separately. Save backups have their own switch. Use **Library** to check files, back up or restore progress, or open Parent Tips.

If your disc says **RBVOCAB**, use the [Reading Blaster Vocabulary](https://github.com/CodaLilitari/reading-blaster-vocabulary-recomp#play-from-your-own-disc) launcher.

## In the game

Click the gate, pick **New Player** and choose **New Mystery**. Press Space to skip the introduction. Try the candles in the dining room. Press **Esc** in the house and choose **Yes** to save. Later pick the same name and **Saved Mystery**. For the companion bookshelf choose **Library → Parent Tips**.

| Inside the mansion | The invitation puzzle |
| --- | --- |
| ![Rave in the foyer between the moving portraits and the staircase](docs/screenshots/game.png) | ![The dining-room activity with four invitations and numbered envelopes](docs/screenshots/activity.png) |

The launcher previews come from the packaged UI. The game screenshots come from a running recompilation with a disposable student. [Disc checks and recipes](docs/launcher.md) · [Playtest details](docs/reading.md)

## Building from source

The steps below are for developers. The Windows ZIP already includes everything needed to build locally from your disc.

The project uses [sp00nznet/pcrecomp](https://github.com/sp00nznet/pcrecomp).
The source tree contains the launcher, Windows host, tests, metadata and
two small translator patches. It contains no retail media, extracted programs,
generated game code, binaries or saves.

### Build on Windows

Use Python 3.11 or newer, Git and Visual Studio with the Desktop
development with C++ workload, x86 MSVC tools and Windows SDK. Run from this
repository in a fresh PowerShell. The build script selects the x86 toolchain.
Keep the compiler tools, Python environment, game and build outputs on a
local disk outside this repository. The tested setup used Python 3.13,
MSVC 19.51 and Windows SDK 10.0.26100.

Use a clean copy of [the pinned toolkit](https://github.com/sp00nznet/pcrecomp/commit/a21419f672449b719a658c2edcc6c2bac198eaab).
Skip the clone steps if you already have that revision.

```powershell
$root = Join-Path $env:LOCALAPPDATA 'RB912'
$kit = Join-Path $root 'pcrecomp'
$python = Join-Path $root 'venv\Scripts\python.exe'
New-Item -ItemType Directory -Force -Path $root | Out-Null
git clone --filter=blob:none --sparse https://github.com/sp00nznet/pcrecomp.git $kit
git -C $kit sparse-checkout set tools runtime/native32 runtime/recomp32 runtime/cdda
git -C $kit checkout --detach a21419f672449b719a658c2edcc6c2bac198eaab
py -3 -m venv (Join-Path $root 'venv')
& $python -m pip install -r .\requirements.txt

$image = 'C:\Discs\Reading Blaster Ages 9-12 (English) Version 1.0.2c.BIN'
.\build-reading.ps1 -Image $image -PCRecomp $kit -Python $python -OutputRoot (Join-Path $root 'builds') -SmokeTest
```

Replace `$image` with the path to your raw BIN. The file name is immaterial.
This profile expects 2,352-byte sectors and SHA-256
`e321434cf4368adb802a0c090d3a089aed1695f014d95ef09b659d8318f6600d`.
The BIN supplies all required files. Keep the CUE with your archival copy.
Other editions and converted ISOs need their own profiles.

Each build uses a fresh directory. The patches apply to a disposable copy
of the Python tools there. The toolkit checkout stays clean. Omit `-SmokeTest`
to skip the private-desktop playthrough. The smaller
[translation baseline](docs/baseline.md) is available separately.

### Play

Open `play\RaveReading.exe`. Keep the whole `play` folder together in a
writable location. For the guide, run `.\RaveReading.exe --parents` from
that folder. A new build starts with a new player list. To move progress,
close the game and back up the entire `RBMPlays` directory, including
`RBMPlays.rmy` and the individual `.mys` files.

- Click the gate, choose **New Player**, type a name, then choose **OK**.
- Pick **New Mystery** or click the **Explore Mode** heading before choosing
  a level. Press **Space** during the new mystery introduction to skip it.
- After the porch door opens, click through it. The PDA at bottom left
  provides a map. In the dining room, click the candles to start a puzzle.
- Press **Esc** in the house and choose **Yes** to save. On the next
  launch select the same player and **Saved Mystery**.

### Validation and scope

The linked build checks 14,198 dispatch entries across nine modules and
3,297 distinct constant call or jump targets. The automated playthrough
creates a disposable player, saves and restores a mystery, visits the dining
room, places an invitation, checks that declining a save leaves progress
unchanged, and opens and closes a Parent Tips book. The test also compares
regions of the rendered frames with original background pixels. See
[the implementation and test notes](docs/reading.md) for evidence and limits.

Run the source tests without a game image. The Windows launcher tests use the .NET Framework compiler.

```powershell
& $python -B -m unittest discover -s .\tests
```

This is a playable development build. Full game completion, printing,
all activities and every audio device remain unverified. The legacy Windows
Help viewer and external programs are disabled. See `MANUAL.PDF` on the
disc for the original instructions.

### PCRecomp patches

The build applies both fixes to a temporary copy of the pinned toolkit.
You can build directly from this repository without checking out either PR.

- [PCRecomp #423](https://github.com/sp00nznet/pcrecomp/pull/423) adds the
  forward jumps and fallthroughs that the translator missed at its scan limit.
- [PCRecomp #424](https://github.com/sp00nznet/pcrecomp/pull/424) recognizes
  the exception frames used by Atlas and Parent Tips and keeps adjacent
  scope tables separate.

See the [test results](docs/reading.md#two-fixes-against-pcrecomp) and
the [upstream license](patches/LICENSE.pcrecomp).
