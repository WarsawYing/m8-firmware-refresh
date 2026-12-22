# M8 Firmware Refresh 1.4 · 普通版 MENU R2

[English](README.md) · [中文拍摄手册 · PDF](docs/1.4/M8-Refresh-1.4-zh-CN.pdf) · [三张宣传图](docs/1.4/posters/) · [下载 ver1.4 源码 ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.4.zip) · [查看 ver1.3](https://github.com/WarsawYing/m8-firmware-refresh/tree/ver1.3)

**肩屏看 ISO，取景器调曝光补偿。** 打开 M8-D 模式，拍完照片背屏保持熄灭。想回看时，按 PLAY。

下图由普通版固件仿真生成。点开图片可查看大图。

| 原厂 MENU 最下方的两个新选项 | M8-D 下按 SET 打开设置 |
| :---: | :---: |
| [<img src="docs/1.4/screens/menu.png" width="320" alt="原厂 MENU 最下方的两个新选项">](docs/1.4/screens/menu.png) | [<img src="docs/1.4/screens/m8-d.png" width="320" alt="M8-D 下按 SET 打开设置">](docs/1.4/screens/m8-d.png) |

## M8-D 与肩屏

在原厂 MENU 末尾、2.014 下方选择一项，按 SET 展开，用 ↑ ↓ 或后拨轮选择，再按 SET 确认。两项可以单独设置。

| 菜单 | 操作 |
| --- | --- |
| [Top LCD](docs/1.4/screens/top-lcd.png) | Shots 显示余量。ISO 显示手动感光度，160、320、640 原样显示，125 和 250 分别代表 1250 和 2500。 |
| M8-D Mode | On 关闭日常背屏提示和普通自动回放。按 PLAY 看照片，按 SET 打开设置。 |

M8-D 下，单按 ↑ 或 ↓ 临时查看手动 ISO。同向短按两次解锁，肩屏短暂显示 16、32、64、12 或 25。下一次按 ↑ 降低、↓ 提高。半按快门或停约 2.3 秒重新锁定。按住 INFO 暂看肩屏另一项。

快门盘置 A，保持第一压力点测光，后拨轮转一格唤出取景器提示，继续转动每格调整 1/3 EV。负值有负号，正值省略加号。松手退出。

按 SET 后，INFO 打开色表，MENU 打开原厂参数页。退出 M8-D 时按 SET，第一行用左右键改为 Off，再按 SET。普通模式下可按 INFO、→、↑，把 ISO Key 改为 Double，双按只开列表。重新开机恢复 Shots、Off、Single 和原厂色彩。

## 普通模式

| 在 ISO 列表中转动后拨轮 | 待机转拨轮调整曝光补偿 |
| :---: | :---: |
| [<img src="docs/1.4/screens/iso-list.png" width="320" alt="在 ISO 列表中转动后拨轮">](docs/1.4/screens/iso-list.png) | [<img src="docs/1.4/screens/ev.png" width="320" alt="待机转拨轮调整曝光补偿">](docs/1.4/screens/ev.png) |

- 待机按 ↑ 降低 ISO，↓ 提高。列表打开后可转后拨轮选档。待机拨轮首格唤出曝光补偿，此后每格调整 1/3 EV。
- INFO 打开色表。用 ↑ ↓ 或拨轮选择，SET 绑定并应用 A，← 绑定并应用 B。B 初始为固定黑白。返回待机后按 → 切换。看到结果后按 INFO 或半按快门退出。
- 红框表示浏览位置，绿色 Last 标出上次成功发送的表。Busy 时等待写卡结束。出现 LUT unknown 或 DSP error 时，空闲后用原绑定键重试。传输成功不保证 Blackfin 已切换矩阵。关机清除绑定和偏移。
- 待机按 ← 打开白平衡，再按 → 进入网格。方向键预选，SET 应用。INFO 或半按快门放弃未提交移动。
- 色表对照建议用全尺寸 JPG、sRGB、标准饱和度和标准对比度。回放过滤保留 BIA 文件，删除照片时同编号配套文件可能一起删除。

| 按 SET 将 KODACHRM 绑定到 A | 重开 INFO，绿色 Last 标出上次发送的色表 |
| :---: | :---: |
| [<img src="docs/1.4/screens/sent.png" width="320" alt="按 SET 将 KODACHRM 绑定到 A">](docs/1.4/screens/sent.png) | [<img src="docs/1.4/screens/last.png" width="320" alt="重开 INFO，绿色 Last 标出上次发送的色表">](docs/1.4/screens/last.png) |

## JPG 校正

| 在机身状态页按 ↓ 进入校正 | 盖好镜头盖，准备拍第一张暗帧 |
| :---: | :---: |
| [<img src="docs/1.4/screens/stats.png" width="320" alt="在机身状态页按 ↓ 进入校正">](docs/1.4/screens/stats.png) | [<img src="docs/1.4/screens/armed.png" width="320" alt="盖好镜头盖，准备拍第一张暗帧">](docs/1.4/screens/armed.png) |

在普通模式按 INFO、→、↓ 进入校正。盖好镜头盖，用单张、全尺寸 JPG Fine 和固定白平衡，在相同设置下拍三张。每张都先按 SET，再按快门，等写卡结束。可从 ISO 160 和 1/500 秒试起。

复核页按 → 仅在本次开机试用，按 SET 保存并应用。要保存时，先将 `BlankSlots/` 内的 `M8PIXEL0.M13` 和 `M8PIXEL1.M13` 放在卡根目录。保留已有同名记录，避免用空模板覆盖。校正首页按 ↑ 停用。重新开机先拍一张全尺寸 JPG，再进入校正首页，按 → 选择最新记录或 ↓ 选前一份，按 SET 载入。校正仅影响后续全尺寸 JPG，RAW 和 DNG 保持原样。

## 本地构建与验证

适用于初代 Leica M8。自备原厂 2.014，直接运行本分支的构建脚本，无需下载早期版本。仓库不含固件镜像。当前验证限于离线构建与仿真，实机启动、写卡和恢复仍待验证。升级失败可能导致机身无法再通过 SD 卡恢复。

解压源码，自备原厂 M8 **2.014**。其他版本包括 2.024 均无法通过输入校验。在 macOS 上准备 Python 3.12、Xcode 命令行工具中的 Apple clang 和 `xcrun llvm-nm`，以及支持 ELF 的 `ld.lld`。脚本会从 PATH 或稳定版 Rust 工具链查找链接器，也可设置 `ARM_LD` 为其完整路径。验证环境使用 Apple clang 17.0.0（1700.6.4.2）。编译器差异可能改变布局并触发构建中止。

```sh
/path/to/python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B build.py /path/to/m8-2_014.upd
(cd build/ver1.4 && shasum -a 256 -c SHA256SUMS)
.venv/bin/python -B verify.py build/ver1.4
```

脚本在临时目录逐级构建和核对摘要。最终输出写到新目录 `build/ver1.4/`，也可用 `--output DIR` 指定其他新目录。将同一路径传给 `verify.py` 可以直接检验产物。Unicorn 仿真需要 JIT 可执行内存。

```text
SHA-256
2.014    99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0
ver1     da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
1.2 R1   b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31
1.3 E5   dbd3c8e41ae3bfd1f975c2a5743eaaa2dc3a7fec15e7b6e9651cec4b7fc59250
1.4 R2   f3996668cd24afc8751a0d7017134b8a6d8da77ed729bfa9fc8d3a4240e5c2ee
```

离线验证覆盖长曝光回放、保护及成组删除、JPG 编码块的点线校正、色表发送前的数据和 81 个白平衡位置。另核对 MENU 两个入口、36 组肩屏数据和 32 组自动回放组合。

## 额外七张色表

`extras.py` 从用户自备的 ROGER WANG 33³ sRGB CUBE 生成 ETERNA、FUYUNO、HARUBENI、PRONEG、PROVIA、REALAACE 和 VELVIA。用 `--help` 查看所需文件名。脚本核对输入和输出 SHA-256，拒绝覆盖已有表。原始 CUBE 需自行取得。

```sh
.venv/bin/python -m pip install scipy==1.17.1
.venv/bin/python -B extras.py --help
.venv/bin/python -B extras.py /path/to/cubes build/ver1.4/PROFILES
.venv/bin/python -B verify.py build/ver1.4
```

## 自选 CUBE 转换

默认构建从项目已有参数生成 DEFAULT、KODACHRM 和 PORTRA16。PROFILES 中保留 DEFAULT，合计最多十张。其他风格请自行提供输入和输出范围均为 0–1 的三维 sRGB CUBE。输出文件名使用 1–8 位大写英文字母或数字。

```sh
.venv/bin/python -B profiles.py mylook.cube MYLOOK.LUT
```

如需复现 R1 的两阶段拟合，在项目环境中安装 `scipy==1.17.1`，对 33³ CUBE 追加 `--fit-seed`。已有可信的同风格旧表时，也可改用 `--seed old.LUT`。省略这两个选项时从中性曲线起步。JSON 报告给出初始结果与优化结果在 16,500 个独立合成样本上的 ΔE00 中位数和 P95，反映模型拟合误差，实拍效果待验证。

## 致谢

感谢两位原作者公开源码和研究记录。

- **gasdevmco** 实现了 RAW 设置保留、机内 14-bit DNG、机身数据显示、后拨轮 EV／ISO 和读卡加载色表。 [GitHub 主页](https://github.com/gasdevmco) · [采用的源码 · v0.9.0](https://github.com/gasdevmco/leica-m8-firmware/tree/8e0f7ec57394db201899e3f3fcc52dc0d481bbd8) · [MIT 许可](upstream/gasdevmco-v0.9.0/LICENSE)
- **lukebaze** 建立了 Kodachrome 64 和 Portra 160 的色彩模型，并开发了将其写入 M8 机内 JPG 流程的工具。 [GitHub 主页](https://github.com/lukebaze) · [采用的源码](https://github.com/lukebaze/LeicaM8-mod/tree/19ab4633d9fe35d6a62c55cc4a3adf7fc4a84351) · [MIT 许可](upstream/LeicaM8-mod/LICENSE)
- **gasdevmco** · [BIA playback filter · v0.11.0](https://github.com/gasdevmco/leica-m8-firmware/blob/v0.11.0/tools/asm/m8_biaskip.s) · [MIT](upstream/gasdevmco-v0.9.0/LICENSE)
