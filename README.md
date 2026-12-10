# M8 Firmware Refresh

[简体中文](README.zh-CN.md) · [Download ver1 source ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.zip)

**ver1 · Leica M8 · firmware 2.014**

Use the source ZIP and your own original Leica M8 2.014 update file to [build the ver1 update locally](#build-the-update).

M8 Firmware Refresh puts ISO, exposure compensation, white balance and two JPG looks within reach of the rear controls. It brings together in-camera 14-bit DNG and the Kodachrome 64 and Portra 160 looks, with a new shooting workflow for the original M8.

![Shooting controls and the two-axis white balance adjustment](docs/controls-en.png)

## While shooting

| Control | Action |
| --- | --- |
| **↑ / ↓** | Raise or lower ISO one step immediately. |
| **Rear dial** | The first click opens exposure compensation. Each following click adjusts it by ⅓ EV. |
| **←** | Open the camera's white balance menu. Press **→** from the list for blue–amber and green–magenta adjustment, four steps from centre in each direction. **SET** centres both axes. |
| **→** | Switch between JPG looks A and B. B starts as black and white. |
| **INFO** | Browse looks on the SD card. **SET** assigns and applies the highlighted look to A. **←** does the same for B. **→** opens camera statistics. |

The arrow shortcuts are available when the camera is awake and the rear screen is off. Choose **sRGB / Standard saturation** for A/B switching and white balance shift. The selected looks and shift values last until power-off.

For the built-in JPG looks, select **Adobe RGB** for Kodachrome 64, **ECI RGB** for Portra 160, or **sRGB / Low saturation** for black and white. **JPG fine+RAW** saves a JPG alongside a `.RAW` file containing 14-bit DNG data.

## Build the update

1. Download and extract the ver1 source ZIP. It includes the patches, build scripts and colour profiles' source parameters.
2. Get the original Leica M8 **2.014** update file, `m8-2_014.upd`, and note its path.
3. Open a terminal in the extracted source folder and run the commands below on macOS. Replace `/path/to/m8-2_014.upd` with the path from step 2.

On macOS, use Python 3.12, Xcode command-line tools and an ELF-capable `ld.lld`. The build looks for `ld.lld` on `PATH` and in the stable Rust toolchain. You can also set `ARM_LD` to the linker’s full path.

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py /path/to/m8-2_014.upd
```

The build checks the input's SHA-256 and creates `build/ver1/M8-2_014.UPD` and `build/ver1/PROFILES/`. The profile folder contains `DEFAULT.LUT`, `KODACHRM.LUT` and `PORTRA16.LUT`. Copy the update and the `PROFILES` folder to the SD card root and follow the [Leica update instructions](https://leica-camera.com/sites/default/files/Instruction%20Firmware%20Update%20M8_M9_MM_ME_en.pdf).

Compare the generated update against the ver1 SHA-256 below.

```text
da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
```

## Credits

Thank you to the original authors for sharing their code and research.

- **gasdevmco** developed the persistent RAW setting, in-camera 14-bit DNG, camera statistics, rear-dial EV/ISO and the SD-card profile loader. [GitHub profile](https://github.com/gasdevmco) · [Source used · v0.9.0](https://github.com/gasdevmco/leica-m8-firmware/tree/8e0f7ec57394db201899e3f3fcc52dc0d481bbd8) · [MIT license](upstream/gasdevmco-v0.9.0/LICENSE)
- **lukebaze** developed the Kodachrome 64 and Portra 160 models and the tools for applying them to the M8’s JPG pipeline. [GitHub profile](https://github.com/lukebaze) · [Source used](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) · [MIT license](upstream/LeicaM8-mod/LICENSE)
