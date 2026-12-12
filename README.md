# SiruiLights · SIRUI 灯控

**English** · [中文](#中文说明)

An unofficial, retro **Windows 98–style** desktop controller for **SIRUI T60X / C60X** Bluetooth LED video lights. Control all your lights from your PC, with no phone needed.

![Screenshot](docs/screenshot.png)

![Modern light theme, English](docs/screenshot-modern.png)

> ⚠️ This is a personal hobby project. It is **not affiliated with, endorsed by, or supported by SIRUI**. The Bluetooth protocol was worked out by observing the official app's traffic. Use at your own risk.

## Download

Grab **`SiruiLights.exe`** from the [latest release](../../releases/tag/latest). It's a single portable file: no installer, no Python, and it writes no files. The chosen theme and language are remembered in the registry under `HKEY_CURRENT_USER\Software\SiruiLights`.

The first time you run it, Windows SmartScreen may say *"Windows protected your PC"* because the exe isn't code-signed. Click **More info → Run anyway**.

## Features

- **Finds your lights automatically.** Each light that is found gets its own panel; nothing is hard-coded.
- **Connects to every light it finds**, so each one responds directly and reports its own battery level. If a light can't be reached directly, commands are relayed through a connected light instead (a C60X relays to every light, a T60X only to other T-series lights).
- **Per light:** on/off, brightness, colour temperature, green/magenta (T series), and hue/saturation (T series).
- **All lights at once:**
  - a master switch
  - colour-temperature presets (2500 / 3200 / 5600 / 6500 K)
  - brightness presets (1 / 4 / 10 / 30 / 70 / 100 %)
  - colour presets, hue and saturation
- **Offline lights are easy to spot:** an online light's title bar is blue and an offline one's is grey, like active and inactive Win98 windows.
- **Battery level** of each light, and **estimated power draw** per light and in total (rated power × brightness; the lights don't report real consumption).
- **Effects**: all 12 on the C60X, and the T60X's 13 system effects and 10 pixel effects, with speed control.
- **Themes:** six Win98-style colour schemes plus modern light and dark themes.
- **English and Chinese UI**, picked from the system language and switchable from the title bar.
- Each light is set to **2500 K and 1 %** the first time the app reaches it. The lights can't report their current state, so this keeps the app and the lights in sync.

## Supported lights

| Model | Tested | Controls |
|---|---|---|
| SIRUI **T60X** | ✅ | on/off, brightness, 2500–10000 K, green/magenta, hue/saturation |
| SIRUI **C60X** | ✅ | on/off, brightness, 2500–6500 K, fan |

Other SIRUI lights that advertise a name like `T60X-1A2B` / `C60X-3C4D` will probably show up too, but they haven't been tested. Reports are welcome.

## Requirements and limitations

- Windows 10/11 with Bluetooth LE.
- **Each light accepts only one connection at a time.** Close the SIRUI phone app before using this app, or use the **断开 (Disconnect)** button here so the phone can connect.
- The lights don't report their state back, so changes made from the phone app aren't reflected in this app.
- At very low brightness, pale colours can look purplish. This is a property of the LEDs, not the app.

## Build from source

Every push to `main` builds the exe on GitHub Actions ([`.github/workflows/build.yml`](.github/workflows/build.yml)). To build locally on Windows, double-click `build_SiruiLights.bat`, or run:

```bat
:: install the Bluetooth library and the packager
python -m pip install bleak pyinstaller
:: build a single windowed exe with the icon
python -m PyInstaller --onefile --windowed --name SiruiLights --icon sirui.ico --collect-all bleak --collect-all winrt sirui_gui.py
```

| File | What it is |
|---|---|
| `sirui_gui.py` | The Win98-style window (tkinter) |
| `sirui_link.py` | Bluetooth connection manager (bleak): scanning, relay-light selection, reconnection |

## Protocol notes

Commands are written to GATT characteristic `FFF2` (service `FFF0`) as 23-byte frames:

```
FF | target ID (2 bytes) | 00 × 10 | FF | cmd | 05 | 5 parameter bytes | Fletcher-16 checksum (2 bytes)
```

The target ID is the last two bytes of a light's MAC address, which is also the 4-hex suffix of its name. The checksum covers `cmd`, `05` and the 5 parameter bytes.

| cmd | Meaning | Parameters |
|---|---|---|
| `10` | Power | `01` on / `00` off, then 4 × `00` |
| `11` | White | Kelvin (uint16, little-endian), brightness 0–100, green/magenta 0–100 (50 = neutral), `00` |
| `12` | Colour (HSI) | hue (uint16, little-endian, 0–360), saturation 0–100, brightness 0–100, `00` |
| `20` | Fan (C60X) | `01` on / `00` off, then 4 × `00`. With the fan off the light caps brightness at 20 % |
| `14` | T60X system effect | effect 0–12, speed as a letter (`41`=A, `42`=B, …), brightness 0–100, `00`, `00` |
| `19` | T60X pixel effect | effect 0–9, speed letter A–C, then three colour indexes (top, bottom, background) into: 3200K, 6500K, red, yellow, green, cyan, blue, purple |
| `37` | C60X effect | either: effect number, state, brightness, speed, `00` (effects 1, 2, 4, 9); or: effect number, Kelvin (uint16 LE), brightness, speed (effects 3, 7, 8, 11) |
| `38` `39` `3A` `3B` | C60X effects Flash, Lightning, Explosion, Fireworks | Kelvin (uint16 LE), brightness, speed, then the single/loop switch (`00` / `01`) |

Before sending commands, the app writes `E1` to `FFF2` and `FE 1D 00 1D 3A` to `FFE2`. The MTU must be larger than 23, so request at least 27.

Each light notifies its battery level on `FFE1` as the text `AT+SETADCV=NNN`. On the T60X, `095` means charging and `100` means fully charged; other values are a voltage-based percentage that sags at high brightness.

---

## 中文说明

[English](#siruilights--sirui-灯控) · **中文**

一个非官方的 **Windows 98 复古风格**桌面程序，用来控制 **思锐 SIRUI T60X / C60X** 蓝牙摄影灯。在电脑上就能控制所有灯，不用掏手机。

> ⚠️ 这是个人兴趣项目，**与思锐 SIRUI 公司无关，也未获其认可或支持**。蓝牙协议是通过观察官方 app 的通信分析出来的，使用风险自负。

### 下载

到 [latest 发布页](../../releases/tag/latest) 下载 **`SiruiLights.exe`**。单文件便携版，不用安装，不用装 Python，也不会在电脑上留下任何文件。选过的主题和语言记在注册表 `HKEY_CURRENT_USER\Software\SiruiLights` 里。

第一次运行时，Windows SmartScreen 可能会提示"Windows 已保护你的电脑"，这是因为 exe 没有付费代码签名。点 **更多信息 → 仍要运行** 即可。

### 功能

- **自动发现附近的灯**：每发现一盏就加一个控制面板，不写死灯的数量和型号。
- **扫到哪盏连哪盏**：每盏灯都直接连接，响应快，还能显示各自的电量。某盏灯直连不上时，会改由已连上的灯转发命令（C60X 能转发给所有灯，T60X 只能转发给其他 T 系列）。
- **单盏灯**：开关、亮度、色温、品绿（T 系列）、色相/饱和度（T 系列）。
- **全部灯**：
  - 总开关
  - 色温预设（2500 / 3200 / 5600 / 6500 K）
  - 亮度预设（1 / 4 / 10 / 30 / 70 / 100 %）
  - 彩色预设、色相和饱和度
- **在线状态一眼看出**：在线的灯标题栏是蓝色，离线的是灰色，和 Win98 的活动窗口、非活动窗口一样。
- **电量和估算功耗**：每盏灯的电量；估算功耗有单盏和总计（额定功率 × 亮度；灯不会回报真实功耗）。
- **特效**：C60X 的 12 种，T60X 的 13 种系统特效和 10 种像素特效，可调速率。
- **主题**：六套 Win98 风格配色，外加现代浅色、现代深色。
- **中英文界面**：按系统语言自动选择，标题栏右上角可以切换。
- 本次运行中第一次连上某盏灯时，会把它设成 **2500 K、亮度 1%**。灯无法回报自己的状态，这样能保证界面和灯一致。

### 支持的灯

| 型号 | 实测 | 可调 |
|---|---|---|
| 思锐 **T60X** | ✅ | 开关、亮度、2500–10000 K、品绿、色相/饱和度 |
| 思锐 **C60X** | ✅ | 开关、亮度、2500–6500 K、风扇 |

其他广播名称形如 `T60X-1A2B` / `C60X-3C4D` 的思锐灯大概率也能识别，但没有测试过，欢迎反馈。

### 使用要求和限制

- Windows 10/11，电脑要有低功耗蓝牙（BLE）。
- **灯同一时间只接受一个连接**。用这个软件前先关掉手机上的 SIRUI app；或者在本软件里点"断开"，让手机连。
- 灯不会回报状态，所以在手机 app 上做的修改，本软件看不到。
- 极低亮度下，淡色可能显得偏紫，这是 LED 本身的特性，不是软件的问题。

### 从源码打包

每次推送到 `main` 分支，GitHub Actions 会自动打包 exe（见 [`.github/workflows/build.yml`](.github/workflows/build.yml)）。也可以在任意 Windows 电脑上双击 `build_SiruiLights.bat` 自己打包，或者手动运行：

```bat
:: 安装蓝牙库和打包工具
python -m pip install bleak pyinstaller
:: 打包成带图标的单文件 exe
python -m PyInstaller --onefile --windowed --name SiruiLights --icon sirui.ico --collect-all bleak --collect-all winrt sirui_gui.py
```

| 文件 | 作用 |
|---|---|
| `sirui_gui.py` | Win98 风格的界面（tkinter） |
| `sirui_link.py` | 蓝牙连接管理（bleak）：扫描、挑选中转灯、断线重连 |

### 协议说明

控制命令写入 GATT 特征 `FFF2`（服务 `FFF0`），每条 23 字节：

```
FF | 目标ID（2 字节）| 00 × 10 | FF | 命令 | 05 | 5 字节参数 | Fletcher-16 校验（2 字节）
```

目标 ID 是灯 MAC 地址的最后两个字节，也就是灯名末尾那 4 位十六进制。校验和覆盖"命令、05、5 字节参数"这 7 个字节。

| 命令 | 含义 | 参数 |
|---|---|---|
| `10` | 开关 | `01` 开 / `00` 关，后面 4 个 `00` |
| `11` | 白光 | 色温（uint16 小端）、亮度 0–100、品绿 0–100（50 为中性）、`00` |
| `12` | 彩色（HSI）| 色相（uint16 小端，0–360）、饱和度 0–100、亮度 0–100、`00` |
| `20` | 风扇（C60X）| `01` 开 / `00` 关，后面 4 个 `00`。风扇关闭时灯会把亮度限制在 20% |
| `14` | T60X 系统特效 | 特效编号 0–12、速率（字母，`41`=A、`42`=B…）、亮度 0–100、`00`、`00` |
| `19` | T60X 像素特效 | 特效编号 0–9、速率字母 A–C，后面三个是颜色序号（顶色、底色、背景），对应：3200K、6500K、红、黄、绿、青、蓝、紫 |
| `37` | C60X 特效 | 两种格式：编号、状态、亮度、速率、`00`（1、2、4、9 号）；或：编号、色温（uint16 小端）、亮度、速率（3、7、8、11 号）|
| `38` `39` `3A` `3B` | C60X 的闪光灯、闪电、爆炸、烟花 | 色温（uint16 小端）、亮度、速率、单次/循环开关（`00` / `01`）|

发命令前，程序先往 `FFF2` 写 `E1`，往 `FFE2` 写 `FE 1D 00 1D 3A`。MTU 必须大于 23，至少要协商到 27。

每盏灯通过 `FFE1` 的通知回报电量，内容是文本 `AT+SETADCV=NNN`。T60X 上 `095` 表示充电中，`100` 表示已充满；其他数值是按电池电压估算的百分比，开大亮度时会被拉低。
