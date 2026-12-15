# M8 Firmware Refresh 1.2 · R1

[简体中文](README.zh-CN.md) · [Download ver1.2 source ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.2.zip) · [Previous version](https://github.com/WarsawYing/m8-firmware-refresh/tree/ver1)

**Original Leica M8 · 2.014 · offline engineering build.** This source branch contains no firmware image. R1 has passed software checks only. Boot, card writes and colour changes on a camera remain unverified. A failed update can cause data loss or leave a body unable to recover by SD card. This build is for offline evaluation.

## Changes from ver1

- Long exposures still record dark frames. Four playback paths and the image counter now skip uppercase BIA along with RAW. This addresses [the documented playback trigger](https://github.com/gasdevmco/leica-m8-firmware/issues/8). A stall before PLAY remains unexplained.
- INFO distinguishes the selection, A/B assignments and the last acknowledged transfer. The same look can be bound to both slots. Transfer errors clear the ON indicator.
- Preview white balance shifts without rereading the card on each step. **SET applies the shift.** Move to the centre and press SET to reset.
- The two colour matrices use the same blue-column adjustment at the G=B boundary. The Kodachrome and Portra card profiles preserve monochrome at sRGB Low.

| INFO · bindings | White balance shift |
| --- | --- |
| ![INFO](docs/bindings.png) | ![WB](docs/grid.png) |
| ![Statistics](docs/stats.png) | ![Transfer failure](docs/look-failure.png) |

Emulated 320 × 240 screens at 2× scale. Statistics and extra look names are test data.

## Controls

| From | Control |
| --- | --- |
| Awake, screen off | ↑ / ↓ steps ISO. First dial click opens exposure compensation, then each click adjusts ⅓ EV. Half-press to exit. |
| ← White balance | Use the native list. → opens the grid. ← blue, → amber, ↑ green, ↓ magenta. SET applies and stays in the grid. INFO or a half-press discards pending edits. |
| → A/B | A starts at DEFAULT and B at fixed monochrome. Press → to switch or retry. |
| INFO | Browse with ↑ / ↓ or the dial. SET binds and applies A, ← binds and applies B. → opens stats and the build ID. ← returns from stats. INFO exits. |

For card looks and shift use full-size JPEG, sRGB, Standard saturation and contrast. The built-in Adobe RGB, ECI RGB and sRGB Low settings give Kodachrome 64, Portra 160 and monochrome respectively. JPG fine+RAW retains the 14-bit DNG payload in the RAW file.

ON records the last successful transfer response. Dynamic matrix use by the Blackfin processor still needs a camera test. Reopen INFO and explicitly apply to reload a file with the same name. After Busy, wait for writing to finish. After DSP error or LUT unknown, retry with the original binding key, → on A/B, or SET on the grid. Stop if the error persists. Assignments and shift reset at power-off. Back up files before deletion because companion files can be removed together.

## Build and verify

Extract the ZIP. Provide your own original M8 **2.014** file. A different version, including 2.024, will fail the input check. On macOS use Python 3.12, Xcode command line tools including Apple clang and `xcrun llvm-nm`, and ELF-capable `ld.lld` on PATH or in the stable Rust toolchain. Alternatively set `ARM_LD` to its full path. Tested with Apple clang 17.0.0 (1700.6.4.2). Compiler differences can change the code layout and cause a safe build failure.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B build.py /path/to/m8-2_014.upd
(cd build/ver1.2 && shasum -a 256 -c SHA256SUMS)
.venv/bin/python -B verify.py build/ver1.2
```

The builder recreates ver1 in a temporary directory, checks each stage and writes **only R1** to a new `build/ver1.2/`. Use `--output DIR` for another new destination and pass the same directory to `verify.py`. The verifier runs the generated image without rebuilding. Unicorn needs executable memory for JIT.

```text
SHA-256
2.014   99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0
ver1    da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
1.2 R1  b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31
```

The patch changes 3,398 bytes in PXA relative to ver1 and retires one more debug command, `rrmem`, retaining its registration stub. The loader, boot and shutdown paths are unchanged from ver1. The tests exercise playback, incomplete JPGs, counting, protection, grouped deletion, rescan, automatic review, register preservation and 81 shift positions for each of three profiles. Filesystem and display calls are simulated. Real write latency, short writes and recovery remain open risks.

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
