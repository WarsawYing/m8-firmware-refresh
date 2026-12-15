# M8 Firmware Refresh 1.2 · R1

[English](README.md) · [下载 ver1.2 源码 ZIP](https://github.com/WarsawYing/m8-firmware-refresh/archive/refs/heads/ver1.2.zip) · [查看 ver1](https://github.com/WarsawYing/m8-firmware-refresh/tree/ver1)

**适用于初代 Leica M8，基于原厂 2.014。** 本分支仅发布源码，R1 供离线工程验证。尚未验证实机启动、连续写卡和动态色彩切换。刷写失败可能导致数据丢失，机身也可能无法通过 SD 卡恢复。

## 相比 ver1 的变化

- 长曝光仍采集并写入暗帧。四处回放遍历和一处计数同时跳过大写 BIA 和 RAW，针对[已知的回放卡死触发条件](https://github.com/gasdevmco/leica-m8-firmware/issues/8)。未按 PLAY 就停滞的原因仍待确认。
- INFO 分别显示浏览位置、A/B 绑定和上次成功传输的色表。修复先绑定 B 再按 SET 无法绑定 A 的问题。传输异常会清除 ON。
- 白平衡偏移改为先移动光标，按 **SET 应用**。移动时不读卡。归零需移回中心再按 SET。
- 两套矩阵共用蓝色列增量，减少 G=B 分界处的跳变。两款胶片卡表保留 sRGB 低饱和度的固定黑白效果。

| INFO 与 A/B 绑定 | 白平衡偏移 |
| --- | --- |
| ![INFO](docs/bindings.png) | ![偏移](docs/grid.png) |
| ![统计与版本](docs/stats.png) | ![加载失败](docs/look-failure.png) |

以上是 ARM 仿真绘制的 320 × 240 画面，放大两倍展示。统计值和额外色表名称来自测试数据。

## 拍摄操作

| 场景 | 按键 |
| --- | --- |
| 唤醒后背屏熄灭 | ↑↓ 调 ISO。后拨轮第一格进入曝光补偿，随后每格 ⅓ EV。半按退出。 |
| ← 白平衡 | 原厂列表中按 → 进入偏移网格。← 蓝、→ 琥珀、↑ 绿、↓ 洋红。SET 应用并停留。INFO 或半按放弃未提交的调整。 |
| → 切换 A/B | 初始 A 为 DEFAULT，B 为固定黑白。按 → 切换或重试。 |
| INFO | ↑↓ 或拨轮浏览，SET 绑定至 A，← 绑定至 B，成功后立即应用。→ 查看统计和版本，← 返回。INFO 退出。 |

卡载色表及偏移以全尺寸 JPEG、sRGB、标准饱和度和标准对比度为目标。内置 Adobe RGB 对应 Kodachrome 64，ECI RGB 对应 Portra 160，sRGB 低饱和度对应黑白。JPG fine+RAW 继续把 14-bit DNG 数据保存在 RAW 文件中。

ON 表示最近一次传输收到成功返回。Blackfin 是否动态采用新矩阵仍需实机验证。重读同名文件需重新进入 INFO 并主动应用。遇到 Busy，等待写卡结束。遇到 DSP error 或 LUT unknown，在列表用原绑定键、切换页用 →、网格用 SET 重试。持续失败时停止测试。关机清除绑定和偏移。删除可能连带同编号配套文件，请先备份。

## 本地构建与验证

解压源码，自备原厂 M8 **2.014**。其他版本包括 2.024 均无法通过输入校验。在 macOS 上准备 Python 3.12、Xcode 命令行工具中的 Apple clang 和 `xcrun llvm-nm`，以及支持 ELF 的 `ld.lld`。脚本会从 PATH 或稳定版 Rust 工具链查找链接器，也可设置 `ARM_LD` 为其完整路径。验证环境使用 Apple clang 17.0.0（1700.6.4.2）。编译器差异可能改变布局并触发构建中止。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -B build.py /path/to/m8-2_014.upd
(cd build/ver1.2 && shasum -a 256 -c SHA256SUMS)
.venv/bin/python -B verify.py build/ver1.2
```

构建脚本在临时目录重建 ver1 并逐级校验，仅将 R1 输出到新目录 `build/ver1.2/`。如指定 `--output 其他新目录`，请将相同路径传给 `verify.py`。验证脚本直接读取产物，不会重建固件。Unicorn 仿真需要 JIT 可执行内存。

```text
SHA-256
2.014   99f5254847a92c68086f37b1a4140c359379801b479df12052136abb73f09ed0
ver1    da4c37a7bc5fcd7041348cbd8cd5bb30fa8f326a3db9cfaffa6c6b1f5e1d10b7
1.2 R1  b0e3e587e7d737d77b96c0941bb7e2f087e8284aafda8ac031dd8e9a8954ac31
```

与 ver1 相比，仅 PXA 内 3,398 字节发生变化。新增停用一条调试命令 `rrmem`，保留注册入口。启动、升级和关机路径与 ver1 一致。测试覆盖回放、未完成 JPG、计数、保护、成组删除、重扫、自动回放、寄存器保护及三张色表各 81 个偏移位置。文件系统和显示由测试程序模拟。实际写卡时延、短写和故障恢复仍需验证。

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
