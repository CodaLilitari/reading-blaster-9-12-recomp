# Stock PCRecomp baseline

This small build is a control for the playable recompilation. Both use the
same English RB912 1.0.2c disc and toolkit commit
`a21419f672449b719a658c2edcc6c2bac198eaab`. The control uses the stock
decoder and C writer with the local catalog driver. It does not apply
the two patches in `patches/` or launch any code from the disc.

After [setting up the build tools](../README.md), run the following in
the same PowerShell with the same three paths.

```powershell
.\reproduce.ps1 -Image $image -PCRecomp $kit -Python $python
```

The control starts with each PE entry and its exports, then follows
two levels of direct calls. The tools compare the image and module
hashes with `targets.json` and check the generated catalogs, code
fingerprints, dispatch entries and i386 COFF objects against
[exports.json](exports.json).

| Module | PE entry | Exports | Functions | Direct targets beyond catalog | Objects |
| --- | --- | ---: | ---: | ---: | ---: |
| RBM.EXE | `0x00462240` | 1 | 31 | 9 | 2 |
| RBM.DLL | `0x100753D0` | 2 | 36 | 20 | 2 |

All four objects compiled locally. The outside targets are expected with
the depth limit. This count is independent of the missing dispatch targets
in the full-image experiment documented in [reading.md](reading.md).
Use `build-reading.ps1` to produce the playable application.
