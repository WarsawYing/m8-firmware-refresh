# M8 Firmware Refresh

[English](README.md) · [下载 ver1 源码 ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.zip)

**ver1 · Leica M8 · 固件 2.014**

下载源码 ZIP，准备自己的徕卡 M8 原厂 2.014 更新文件，即可[在本机生成 ver1 刷机包](#自行生成刷机文件)。

M8 Firmware Refresh 把 ISO、曝光补偿、白平衡和彩色／黑白切换放到拍摄时随手可用的按键上。在初代 M8 上整合机内 14-bit DNG 与 Kodachrome 64、Portra 160 的直出色彩，并重新设计了拍摄时的操作流程。

![拍摄快捷键与两轴白平衡微调](docs/controls-zh-CN.png)

## 拍摄操作

| 操作 | 功能 |
| --- | --- |
| **↑／↓** | 第一按就升／降一级 ISO。 |
| **后拨轮** | 第一格打开曝光补偿，随后每格调整 ⅓ EV。 |
| **←** | 打开机身白平衡列表。在列表按 **→** 进入蓝–琥珀、绿–洋红两轴微调，每个方向四格，按 **SET** 回到中心。 |
| **→** | 在 A、B 两套 JPG 色表间切换。B 开机默认为黑白。 |
| **INFO** | 浏览卡上的色表。按 **SET** 把选中的色表设为 A 并应用，按 **←** 设为 B 并应用，按 **→** 查看机身数据。 |

方向键快捷操作在机身已唤醒、背屏熄灭时使用。切换 A/B 或微调白平衡时，选择 **sRGB／Standard 饱和度**。选中的色表及微调数值保留到本次关机。

机内预置色彩可通过色彩管理选择。**Adobe RGB** 对应 Kodachrome 64，**ECI RGB** 对应 Portra 160，**sRGB／Low 饱和度**对应黑白。选择 **JPG fine+RAW** 后，每张照片同时保存 JPG 和一份以 `.RAW` 为扩展名的 14-bit DNG。

## 自行生成刷机文件

1. 下载并解压 ver1 源码 ZIP。里面有补丁源码、构建脚本和色表参数。
2. 准备一份徕卡 M8 原厂 **2.014** 更新文件 `m8-2_014.upd`，记下它的路径。
3. 在 macOS 上打开终端，进入解压后的源码目录，运行以下命令。把 `/path/to/m8-2_014.upd` 换成上一步的实际路径。

在 macOS 上使用 Python 3.12、Xcode 命令行工具和支持 ELF 的 `ld.lld`。构建程序会在 `PATH` 和 Rust stable 工具链中查找 `ld.lld`，也可通过 `ARM_LD` 指定完整路径。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python build.py /path/to/m8-2_014.upd
```

构建程序核对输入文件的 SHA-256 后生成 `build/ver1/M8-2_014.UPD` 和 `build/ver1/PROFILES/`。色表目录内有 `DEFAULT.LUT`、`KODACHRM.LUT` 和 `PORTRA16.LUT`。将更新文件及 `PROFILES` 目录复制到 SD 卡根目录，按[徕卡固件更新说明](https://leica-camera.com/sites/default/files/Instruction%20Firmware%20Update%20M8_M9_MM_ME_en.pdf)操作。

ver1 更新文件的 SHA-256 如下。

```text
da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
```

## 致谢

感谢两位原作者公开源码和研究记录。

- **gasdevmco** 实现了 RAW 设置保留、机内 14-bit DNG、机身数据显示、后拨轮 EV／ISO 和读卡加载色表。 [GitHub 主页](https://github.com/gasdevmco) · [采用的源码 · v0.9.0](https://github.com/gasdevmco/leica-m8-firmware/tree/8e0f7ec57394db201899e3f3fcc52dc0d481bbd8) · [MIT 许可](upstream/gasdevmco-v0.9.0/LICENSE)
- **lukebaze** 建立了 Kodachrome 64 和 Portra 160 的色彩模型，并开发了将其写入 M8 机内 JPG 流程的工具。 [GitHub 主页](https://github.com/lukebaze) · [采用的源码](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) · [MIT 许可](upstream/LeicaM8-mod/LICENSE)
