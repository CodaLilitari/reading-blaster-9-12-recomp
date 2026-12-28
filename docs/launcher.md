# Reading Blaster Ages 9–12 player guide

[Download the Windows x64 ZIP](https://github.com/CodaLilitari/reading-blaster-9-12-recomp/releases/download/v0.1.0/ReadingBlaster912-Windows-x64.zip) · [Checksums](https://github.com/CodaLilitari/reading-blaster-9-12-recomp/releases/download/v0.1.0/SHA256SUMS.txt) · [Source and controls](../README.md)

## Set up once

Use 64-bit Windows 10 or 11 with .NET Framework 4.8. Leave **1 GiB free** on the library drive for setup. The launcher includes the build tools and reads your local image directly. You can do the whole setup offline.

The installed player and its data use about 183 MiB on the tested edition. Keep extra space for the launcher, saves, backups and any older versions you retain. If your disc says **RBVOCAB**, use the [Reading Blaster Vocabulary](https://github.com/CodaLilitari/reading-blaster-vocabulary-recomp#play-from-your-own-disc) launcher.

Select the original BIN, or keep the CUE and BIN together and choose the CUE. The supported CUE names a single local MODE2/2352 data track starting at 00:00:00. The size and hash below are for the BIN. A converted ISO has a different sector layout.

| Disc check | Expected value |
| --- | --- |
| Volume and edition | **RB912** · English 1.0.2c |
| Image size | 203,323,344 bytes |
| SHA-256 | `e321434cf4368adb802a0c090d3a089aed1695f014d95ef09b659d8318f6600d` |

1. Extract **ReadingBlaster912-Windows-x64.zip** into a writable local folder. Keep the launcher and notices together.
2. Start **ReadingBlaster912.exe**. Choose **Browse** or drop one image on the setup window. Use a regular local file on a fixed drive. Copy from removable storage first.
3. Select **Set up and play**. Leave the window open while it verifies the image, translates the program and compiles your x86 player. This takes a few minutes on some PCs.
4. The game starts when setup finishes. Exit the game to return to the launcher. Next time, open **ReadingBlaster912.exe** and click **Play**. You can put the disc image away. Keep it for reinstalling or setting up another computer.

| First launch | Ready to play |
| --- | --- |
| ![Select a disc and choose first-run settings](screenshots/setup.png) | ![Installed game with Enhanced selected and backups enabled separately](screenshots/ready.png) |

The images above are offscreen renders from this release’s Windows controls. The ready screen illustrates a possible configuration. The default is Original with backups off.

### First session

Click the gate, pick **New Player** and choose **New Mystery**. Press Space to skip the introduction. Try the candles in the dining room. Press **Esc** in the house and choose **Yes** to save. Later pick the same name and **Saved Mystery**. For the companion bookshelf choose **Library → Parent Tips**.

| Inside the mansion | The invitation puzzle |
| --- | --- |
| ![Rave in the foyer between the moving portraits and the staircase](screenshots/game.png) | ![The dining-room activity with four invitations and numbered envelopes](screenshots/activity.png) |

These are client screenshots of the recompiled game running in a disposable test session. The launcher art is drawn separately and uses no CD assets.

## Choose a recipe

| Try this | Picture | Sound | When to use it |
| --- | --- | --- | --- |
| **Original** button | Original palette, lens off | Original | Start here to see the game as it ships in this port. |
| **Enhanced** button | Lift shadows, 2× lens | Clear speech | Read small print or bring out detail in shaded scenes. |
| Quiet play | Set the lens and shadows to taste | Night | Reduce loud effects relative to quieter sounds. |
| Reading only | Choose Original, then 2× or 3× | Original | Magnify clues without changing the artwork. |

- To use the **reading lens**, hold **Ctrl** over the main game scene. A live view appears beside the pointer. Release Ctrl to hide it. The lens uses Windows desktop composition and follows only this player’s scene window. Menus, modal dialogs and other apps are outside its scope.
- **Lift shadows** brightens darker colors in supported indexed artwork. Black and colors with a channel at full intensity stay fixed. The game’s resolution, layout and click targets stay the same.
- **Clear speech** gently boosts higher frequencies and softens peaks. **Night** reduces the difference between quiet and loud samples. The game’s final 22,050 Hz 16-bit PCM stream passes through the selected filter as each block is queued. The processing leaves timing, source files and the Windows master volume alone.
- **Back up changed saves before play** is independent of both presets. The launcher remembers the selections for this edition. Change them between sessions.

## Keep your place

The launcher stores this title under `%LOCALAPPDATA%\CodaLilitari\ReadingBlaster912`. The **Library** screen shows the active play folder. You can copy the path from that screen.

The `RBMPlays` folder holds the `.rmy` index and individual `.mys` files. Keep them together. Backups include these plus local `.dat`, `.ini` and `profile.txt` files.

- **Back up now** copies supported save files to a dated folder under `backups`. The launcher checks the copy and reuses the newest backup if nothing changed. The optional automatic backup runs before the next play session. For a fresh copy immediately after playing, close the game and choose **Back up now**.
- **Restore** checks the chosen backup, saves a copy of current progress first, then replaces matching files. Additional files stay in place. Keep a separate copy on another drive for protection against disk loss.
- **Check files** compares installed game files with the checksums recorded at setup. It ignores new student files. If a file is missing or changed, close the game and use **Set up again** with the original image.
- A rebuild creates a new version, carries supported saves forward and switches the active version after a successful build. The older version stays in `versions`. Keep it until you have checked your progress. A new launcher for this edition can use the existing library. Use **Set up again** to compile player changes.
- Moving an older developer build into the launcher is a manual save transfer. Set up the launcher first, exit the game, back up both folders and copy only the progress files listed above with the same relative names. Do not replace the new executable or the disc data.

## If setup stops

Check the disc edition and size first. PowerShell can verify either the download or the disc. Replace the sample paths with your own.

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath '.\ReadingBlaster912-Windows-x64.zip'
Get-FileHash -Algorithm SHA256 -LiteralPath "C:\Discs\Reading Blaster Ages 9-12 (English) Version 1.0.2c.BIN"
```

Compare the first result to **SHA256SUMS.txt** on the release and the second to the table above. A converted image, another language or a different pressing can contain the same title and still fail this check.

Use a short local path with no junctions, links or cloud placeholders. Launch the program as a normal user. If the Windows account path is too long or uses characters the legacy game cannot read, pass a short, writable base folder with `--library`. Use the same argument on future launches. The launcher adds `CodaLilitari\ReadingBlaster912` to that base.

If a build fails, read `setup.log` in the library. Report the edition, release, failed step and error text. Remove names and local paths. Keep all disc files, generated code, the entire local player and student data private.

Mystery creation, save and restore, one invitation placement, declining a second save and the Parent Tips bookshelf have automated coverage. Other activities, printing and full completion remain unverified. Legacy WinHelp and external programs are disabled. The tests exercised audio processing on muted game buffers. They do not establish listening quality on your speakers. If you hear distortion, pick Original under Game audio. [Build, tests and limitations](reading.md)

## Command line

These optional commands use the same library, checks and save handling as the buttons. Setup alone builds and verifies the player. Play reads the saved launcher preferences. Close the launcher before running another command for the same library.

```powershell
$app = '.\ReadingBlaster912.exe'
$path = 'C:\Games\School'
$disc = "C:\Discs\Reading Blaster Ages 9-12 (English) Version 1.0.2c.BIN"
& $app --library $path --install $disc | Out-Host
& $app --library $path --verify | Out-Host
& $app --library $path --play | Out-Host
& $app --library $path --backup | Out-Host
& $app --library $path --parents | Out-Host
```

Use `--preview setup setup.png` or `--preview ready ready.png` without `--library` to render a fresh example image. Preview mode never opens a game or reads student data.

## Building the release ZIP

Players can skip this section. For a conventional developer build see the [README](../README.md). To rebuild this launcher, use 64-bit Windows with .NET Framework 4.8, Git, Python 3.13 and the packages in `requirements.txt`. Use a PCRecomp clone containing [the pinned revision](https://github.com/sp00nznet/pcrecomp/commit/a21419f672449b719a658c2edcc6c2bac198eaab). The packer exports that revision to scratch space. For this package, the compiler check in the x86 bridge also permits the bundled i686 Clang driver with Microsoft assembly syntax. The package applies and tests the two translation fixes described in the README.

Put the following four files in one external input folder. [pack.py](../launcher/pack.py) checks every archive against its pinned SHA-256 before use.

- [Python embeddable package for x64](https://www.python.org/ftp/python/3.13.15/python-3.13.15-embed-amd64.zip) — `python-3.13.15-embed-amd64.zip`
- [Capstone 5.0.9](https://pypi.org/project/capstone/5.0.9/#files) — `capstone-5.0.9-py3-none-win_amd64.whl`
- [pefile 2024.8.26](https://pypi.org/project/pefile/2024.8.26/#files) — `pefile-2024.8.26-py3-none-any.whl`
- [LLVM-MinGW 20261215](https://github.com/mstorsjo/llvm-mingw/releases/tag/20261215) — `llvm-mingw-20261215-ucrt-x86_64.zip`

From this repository, use an external Python environment and a new output folder outside any Git checkout.

```powershell
$python = 'C:\Dev\venv\Scripts\python.exe'
& $python -m pip install -r .\requirements.txt
& $python -B -m unittest discover -s tests -v
& $python -B .\launcher\pack.py --kit C:\Dev\pcrecomp --inputs C:\Dev\archives --out C:\Dev\packages\ReadingBlaster912-0.1.0
```

The packaging inputs are the [listed project sources](../launcher/project-files.txt), the pinned toolkit subset, the compiler files and headers, the embedded Python distribution and its two wheels. No original disc is used when packaging. The tool emits the ZIP and `SHA256SUMS.txt`. Each build receives its own executable metadata, so compare downloaded files against the checksums that accompany that release.

Windows tests exercise the launcher’s actual controls, its handoff to a small test executable, save handling and preview rendering in temporary folders. Filter tests use synthetic samples and palettes when Clang and the Windows SDK are on PATH. The separate game tests require the matching disc or a local player.

[PCRecomp](https://github.com/sp00nznet/pcrecomp) is by sp00nz. The release includes upstream license texts under `Notices`. All original game materials belong to their respective owners. This is an independent preservation project.
