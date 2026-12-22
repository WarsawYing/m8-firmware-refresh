# M8 Firmware Refresh 1.4 · Standard MENU R2

[简体中文](README.zh-CN.md) · [Field guide · 中文 PDF](docs/1.4/M8-Refresh-1.4-zh-CN.pdf) · [Posters](docs/1.4/posters/) · [Download ver1.4 source ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.4.zip) · [Previous version](https://github.com/WarsawYing/m8-firmware-refresh/tree/ver1.3)

**Read ISO on the top LCD and adjust exposure compensation in the finder.** In M8-D mode, the rear screen stays dark after each shot. Press PLAY when you want to review a frame.

The screens below come from the Standard firmware running in an emulator. Click a screen to enlarge it.

| Two new rows at the end of MENU | Press SET in M8-D to open settings |
| :---: | :---: |
| [<img src="docs/1.4/screens/menu.png" width="320" alt="Two new rows at the end of MENU">](docs/1.4/screens/menu.png) | [<img src="docs/1.4/screens/m8-d.png" width="320" alt="Press SET in M8-D to open settings">](docs/1.4/screens/m8-d.png) |

## M8-D and the top LCD

Find both settings below 2.014 in MENU. Press SET to open, choose with ↑ / ↓ or the dial and press SET to confirm. The two controls are independent.

| Menu item | Function |
| --- | --- |
| [Top LCD](docs/1.4/screens/top-lcd.png) | Shots shows remaining capacity. ISO shows manual sensitivity. 160, 320 and 640 read directly. 125 and 250 stand for 1250 and 2500. |
| M8-D Mode | On suppresses routine rear-screen feedback and automatic review. PLAY still shows photos. SET opens settings. |

In M8-D, tap ↑ or ↓ to check manual ISO. Tap twice in the same direction to unlock. The brief codes are 16, 32, 64, 12 and 25. The next ↑ lowers ISO and ↓ raises it. Half-press or wait about 2.3 seconds to relock. Hold INFO to see the other top LCD value briefly.

In aperture priority, hold the first shutter pressure point for metering. Turn the dial one click to show compensation in the finder. Further clicks adjust by 1/3 EV. Only negative values have a sign. Release to exit.

Press SET, then INFO for looks or MENU for camera settings. To leave M8-D, press SET, change the first row to Off with ← / → and press SET again. In normal mode press INFO, →, ↑ and set ISO Key to Double to open the list without stepping. Power-on defaults are Shots, Off, Single and built-in colour.

## Normal controls

| Turn the dial in the ISO list | Turn the dial in standby for exposure compensation |
| :---: | :---: |
| [<img src="docs/1.4/screens/iso-list.png" width="320" alt="Turn the dial in the ISO list">](docs/1.4/screens/iso-list.png) | [<img src="docs/1.4/screens/ev.png" width="320" alt="Turn the dial in standby for exposure compensation">](docs/1.4/screens/ev.png) |

- ↑ lowers ISO and ↓ raises it. Turn the dial in the ISO list to select a value. From standby the first dial click shows exposure compensation. Further clicks adjust by 1/3 EV.
- INFO opens looks. Select with ↑ / ↓ or the dial. SET assigns and applies A, ← assigns and applies B. B starts at fixed monochrome. After the result, exit with INFO or a half-press. Press → in standby to switch.
- The red frame shows the cursor. Green Last identifies the last successful transfer by name. Wait out Busy. Retry LUT unknown or DSP error with the same binding key when idle. A successful response does not confirm Blackfin matrix selection. Bindings and shift reset on power-off.
- ← opens white balance. Press → for the grid. Preview with arrows, apply with SET, discard pending edits with INFO or a half-press.
- For comparisons use full-size JPEG, sRGB and Standard saturation and contrast. Playback skips BIA files. Deletion can remove same-number companions.

| SET assigns KODACHRM to A | Reopen INFO to see the last transfer in green |
| :---: | :---: |
| [<img src="docs/1.4/screens/sent.png" width="320" alt="SET assigns KODACHRM to A">](docs/1.4/screens/sent.png) | [<img src="docs/1.4/screens/last.png" width="320" alt="Reopen INFO to see the last transfer in green">](docs/1.4/screens/last.png) |

## JPEG correction

| Press ↓ in Camera stats for pixel mapping | Fit the lens cap for the first of three dark frames |
| :---: | :---: |
| [<img src="docs/1.4/screens/stats.png" width="320" alt="Press ↓ in Camera stats for pixel mapping">](docs/1.4/screens/stats.png) | [<img src="docs/1.4/screens/armed.png" width="320" alt="Fit the lens cap for the first of three dark frames">](docs/1.4/screens/armed.png) |

In normal mode press INFO, →, ↓. Fit the lens cap, choose single shot, full-size JPEG Fine and fixed white balance. Take three frames with identical settings. Press SET before each exposure and wait for card writing to finish. ISO 160 and 1/500 s are a starting point.

At review, → applies in RAM and SET saves and applies. To enable saving, place both files from `BlankSlots/` at the card root, `M8PIXEL0.M13` and `M8PIXEL1.M13`. Preserve existing records. Press ↑ on the correction home page to disable. After power-on take a full-size JPEG first, return to the correction page, choose latest with → or previous with ↓ and press SET to load. Correction affects subsequent full-size JPEGs only. RAW and DNG are unchanged.

## Build and verify

For the original Leica M8. Supply a stock 2.014 update and build directly from this branch. Earlier releases are reconstructed locally. No firmware image is included. Offline checks do not establish camera boot, card reliability or recovery. A failed update may prevent SD card recovery.

Extract the ZIP. Provide your own original M8 **2.014** file. A different version, including 2.024, will fail the input check. On macOS use Python 3.12, Xcode command line tools including Apple clang and `xcrun llvm-nm`, and ELF-capable `ld.lld` on PATH or in the stable Rust toolchain. Alternatively set `ARM_LD` to its full path. Tested with Apple clang 17.0.0 (1700.6.4.2). Compiler differences can change the code layout and cause a safe build failure.

```sh
/path/to/python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B build.py /path/to/m8-2_014.upd
(cd build/ver1.4 && shasum -a 256 -c SHA256SUMS)
.venv/bin/python -B verify.py build/ver1.4
```

The builder checks the intermediate images in a temporary directory and writes the final output to a new `build/ver1.4/`. For another fresh destination use `--output DIR` and pass the same path to `verify.py`. The verifier reads the supplied output directly. Unicorn needs executable memory for JIT.

```text
SHA-256
2.014    99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0
ver1     da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
1.2 R1   b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31
1.3 E5   dbd3c8e41ae3bfd1f975c2a5743eaaa2dc3a7fec15e7b6e9651cec4b7fc59250
1.4 R2   f3996668cd24afc8751a0d7017134b8a6d8da77ed729bfa9fc8d3a4240e5c2ee
```

Offline checks cover long-exposure playback, protection and grouped deletion, point and line correction in a JPEG tile, pre-transfer data and all 81 white balance positions. Additional checks exercise two MENU targets, 36 top LCD payloads and 32 review combinations.

## Seven additional profiles

Supply your own ROGER WANG 33³ sRGB CUBEs for ETERNA, FUYUNO, HARUBENI, PRONEG, PROVIA, REALAACE and VELVIA. Run `extras.py --help` for exact filenames. The script checks both input and output SHA-256 and refuses to overwrite tables. Original CUBEs are not bundled.

```sh
.venv/bin/python -m pip install scipy==1.17.1
.venv/bin/python -B extras.py --help
.venv/bin/python -B extras.py /path/to/cubes build/ver1.4/PROFILES
.venv/bin/python -B verify.py build/ver1.4
```

## Optional CUBE conversion

The build creates DEFAULT, KODACHRM and PORTRA16 from the existing source parameters. Keep DEFAULT and use up to ten files in PROFILES. Additional styles require your own 3D sRGB CUBE file with unit input and output ranges. Use 1–8 uppercase letters or digits as the filename stem.

```sh
.venv/bin/python -B profiles.py mylook.cube MYLOOK.LUT
```

For the two-stage fit used by R1, install `scipy==1.17.1` in the project environment and append `--fit-seed` for a 33³ CUBE. Alternatively use `--seed old.LUT` with a trusted earlier fit of the same look. Without either flag the fitter starts with the neutral tone curve. The JSON report compares the starting fit and selected result using median and P95 ΔE00 on 16,500 held-out synthetic samples. These results describe a colour model. They do not measure camera output.

## Credits

Thank you to the original authors for sharing their code and research.

- **gasdevmco** developed the persistent RAW setting, in-camera 14-bit DNG, camera statistics, rear-dial EV/ISO and the SD-card profile loader. [GitHub profile](https://github.com/gasdevmco) · [Source used · v0.9.0](https://github.com/gasdevmco/leica-m8-firmware/tree/8e0f7ec57394db201899e3f3fcc52dc0d481bbd8) · [MIT license](upstream/gasdevmco-v0.9.0/LICENSE)
- **lukebaze** developed the Kodachrome 64 and Portra 160 models and the tools for applying them to the M8’s JPG pipeline. [GitHub profile](https://github.com/lukebaze) · [Source used](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) · [MIT license](upstream/LeicaM8-mod/LICENSE)
- **gasdevmco** · [BIA playback filter · v0.11.0](https://github.com/gasdevmco/leica-m8-firmware/blob/v0.11.0/tools/asm/m8_biaskip.s) · [MIT](upstream/gasdevmco-v0.9.0/LICENSE)
