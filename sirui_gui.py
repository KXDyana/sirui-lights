"""SIRUI 灯控（Windows，Python 3.7+，tkinter + bleak）

自动挑一盏灯当中转（C60X 优先，不在线就用 T60X），由它转发命令给其他灯。
不写任何本地文件（便携）。每盏灯第一次连上时设成：开、白光、最暖色温（2500K）、亮度 1%。
面板不写死：扫描到哪盏灯就显示哪盏。
"""
import asyncio
import colorsys
import datetime
import queue
import re
import sys
import threading
import tkinter as tk
from tkinter import ttk

from sirui_link import Link            # 自动挑一盏灯当中转（C60X 优先，不在就用 T60X）

# ---------------------------------------------------------------- 协议 --------

# 窗口左上角 / 任务栏图标（扁平风格摄影灯，32 和 64 像素 PNG，内嵌在程序里，不需要额外文件）
ICON_PNG_32 = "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"
ICON_PNG_64 = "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"

# 不再写死有哪几盏灯：扫描到哪盏就加哪盏的面板。系列决定面板上有哪些控件
FAMILIES = {
    "T": {"rgb": True,  "cct": (2500, 10000)},   # T 系列（如 T60X）：彩色 + 品绿
    "C": {"rgb": False, "cct": (2500, 6500), "fan": True},    # C 系列（如 C60X）：只有白光，带风扇
}


def frame(tid, cmd, payload):
    """23 字节命令：FF + 目标ID + 10×00 + FF + cmd + 05 + 5 字节参数 + Fletcher-16"""
    body = bytes([cmd, 5]) + bytes(payload)
    s1 = s2 = 0
    for x in body:
        s1 = (s1 + x) & 0xFF
        s2 = (s2 + s1) & 0xFF
    return b"\xff" + bytes.fromhex(tid) + bytes(10) + b"\xff" + body + bytes([s1, s2])


def cmd_power(tid, on):
    return frame(tid, 0x10, [1 if on else 0, 0, 0, 0, 0])


def cmd_cct(tid, kelvin, bri, gm=0):
    """gm：品绿偏移 -50..+50（协议里是 0..100，50 为中性）"""
    return frame(tid, 0x11, [kelvin & 0xFF, kelvin >> 8, bri, gm + 50, 0])


def cmd_fan(tid, on):
    return frame(tid, 0x20, [1 if on else 0, 0, 0, 0, 0])      # 风扇开关（抓手机 app 的包得到，C60X）


def cmd_fx(tid, family, n, bri, speed, kelvin, loop=False, colours=(0, 1, 2)):
    """特效命令（全部照手机 app 的抓包）。n 是下拉列表里的第几个（从 1 开始），speed 是 1~5"""
    kind, arg = FX[family][n - 1][2:]
    k = [kelvin & 0xFF, kelvin >> 8]
    if kind == "sys":        # T 系列系统特效：编号、速率（字母 A B C...）、亮度
        return frame(tid, 0x14, [arg, ord("A") + speed - 1, bri, 0, 0])
    if kind == "pixel":      # T 系列像素特效：编号、速率（只有 A B C 三档）、顶色、底色、背景（PIXEL_COLOURS 里的序号）
        return frame(tid, 0x19, [arg, ord("A") + min(speed, 3) - 1] + list(colours))
    if kind == "state":      # C 系列：编号、状态、亮度、速率
        return frame(tid, 0x37, [arg[0], arg[1], bri, speed, 0])
    if kind == "cct":        # C 系列：编号、色温、亮度、速率
        return frame(tid, 0x37, [arg] + k + [bri, speed])
    return frame(tid, arg, k + [bri, speed, 1 if loop else 0])   # "own"：C 系列里自己占一个命令号的特效：色温、亮度、速率、单次/循环


FAN_OFF_MAX = 20     # 关掉风扇时灯自己会把亮度限制在 20%


def cmd_hsi(tid, hue, sat, bri):
    return frame(tid, 0x12, [hue & 0xFF, hue >> 8, sat, bri, 0])


# ---------------------------------------------------------- 蓝牙后台线程 ------
LANG = "zh"          # 界面语言："zh" 或 "en"（启动时按系统语言选，右上角可以切换）


def L(zh, en):
    """界面文字：按当前语言二选一"""
    return zh if LANG == "zh" else en


REG_KEY = r"Software\SiruiLights"     # 主题和语言记在注册表的"当前用户"下面，不在硬盘上留文件


def load_prefs():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            return {name: winreg.QueryValueEx(k, name)[0] for name in ("theme", "lang")}
    except Exception:                     # 没存过，或者不是 Windows
        return {}


def save_prefs(**prefs):
    try:
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_KEY) as k:
            for name, value in prefs.items():
                winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)
    except Exception:
        pass


def system_lang():
    """系统界面是中文就用中文，否则用英文"""
    try:
        import ctypes
        return "zh" if ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF == 0x04 else "en"   # 0x04 = 中文
    except Exception:
        import locale
        return "zh" if (locale.getlocale()[0] or "").lower().startswith(("zh", "chinese")) else "en"


# 日志大多来自蓝牙层（中文）；英文界面下按这张表翻译
LOG_EN = [(r"正在连接 (\S+) …", r"Connecting to \1 …"), (r"已连接 (\S+)", r"Connected to \1"),
          (r"连接 (\S+) 失败：", r"Failed to connect to \1: "), (r"(\S+) 的连接断开", r"\1 disconnected"),
          (r"（(\S+) 的一个旧连接关闭了）", r"(an old connection to \1 closed)"), (r"(\S+) 回报 ", r"\1 reports "),
          (r"还没扫描到 SIRUI 灯（手机上的 SIRUI app 要关掉），继续找 …", "No SIRUI lights found yet (close the SIRUI phone app); still looking …"),
          (r"扫描出错：", "Scan error: "), (r"发送失败：", "Send failed: "), (r"手动断开", "Disconnected by user"),
          (r"恢复自动连接", "Auto-connect resumed"), (r"订阅 (\S+) 的电量回报失败（不影响控制）：", r"Could not subscribe to \1 battery reports (control still works): "),
          (r"发现 ", "Found ")]

# 像素特效可选的 8 种颜色（手机 app 里的顺序，命令里传序号）：(名字, 显示用的颜色)
PIXEL_COLOURS = [("3200K", "#f5c386"), ("6500K", "#fffafa"), ("Red", "#eb3323"), ("Yellow", "#ffff54"),
                 ("Green", "#75fb4c"), ("Cyan", "#75fbfd"), ("Blue", "#0000f5"), ("Purple", "#ea33f7")]

# 特效表（顺序 = 手机 app 里的顺序）：(中文名, 英文名, 命令类型, 参数)，命令格式见 cmd_fx
FX = {
    "T": [(zh, en, "sys", n) for n, (zh, en) in enumerate([
              ("颜色循环", "Colour cycle"), ("闪光灯", "Flash"), ("迪斯科", "Disco"), ("闪电", "Lightning"),
              ("故障灯", "Faulty bulb"), ("电视荧幕", "TV"), ("蜡烛", "Candle"), ("火焰", "Fire"), ("烟花", "Fireworks"),
              ("警车", "Police car"), ("消防车", "Fire engine"), ("救护车", "Ambulance"), ("SOS", "SOS")])] +
         [("像素·" + zh, "Pixel: " + en, "pixel", n) for n, (zh, en) in enumerate([
              ("色彩循环", "Colour cycle"), ("颜色跳变", "Colour jump"), ("单像素移动", "One pixel moving"),
              ("双像素移动", "Two pixels moving"), ("来回追逐", "Chase back and forth"), ("颜色追逐", "Colour chase"),
              ("多颜色", "Multicolour"), ("彩虹", "Rainbow"), ("光剑", "Lightsaber"), ("光剑 II", "Lightsaber II")])],
    "C": [("火焰", "Fire", "state", (1, 1)), ("蜡烛", "Candle", "state", (2, 1)), ("故障灯", "Faulty bulb", "cct", 3),
          ("电视荧幕", "TV", "state", (4, 1)), ("闪光灯", "Flash", "own", 0x38), ("闪电", "Lightning", "own", 0x39),
          ("激光", "Laser", "cct", 7), ("脉冲", "Pulsing", "cct", 8), ("色温循环", "CCT cycle", "state", (9, 0)),
          ("爆炸", "Explosion", "own", 0x3A), ("SOS", "SOS", "cct", 11), ("烟花", "Fireworks", "own", 0x3B)],
}

# 额定最大功率（瓦），来自 SIRUI 官网规格。灯不会回报实际功耗，界面上显示的是"额定功率 × 亮度"的估算值
RATED_W = {"T60X": 20, "C60X": 60}
CHARGING = 95                                    # 灯回报这个数表示正在充电（不是真的 95%）


class Bridge:
    """在独立线程里跑 asyncio + Link；界面线程只通过 send()/pause() 和它打交道"""

    def __init__(self, ui_queue):
        self.ui = ui_queue
        self.loop = asyncio.new_event_loop()
        self.paused = False
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        asyncio.set_event_loop(self.loop)
        self.link = Link(on_status=lambda st: self.ui.put(("link", st)),
                         on_log=lambda m: self.ui.put(("log", m)))
        self.loop.run_until_complete(self.link.run())

    def send(self, key, data):
        self.loop.call_soon_threadsafe(lambda: self.link.send(key, data))

    def set_paused(self, paused):
        self.paused = paused
        asyncio.run_coroutine_threadsafe(self.link.set_paused(paused), self.loop)


# ---------------------------------------------------------------- 界面 --------
def kelvin_rgb(k):
    """色温 → 大致的 RGB（0~1），用来给小色块上色（Tanner Helland 近似公式）"""
    import math
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    return tuple(max(0, min(255, v)) / 255.0 for v in (r, g, b))


def throttled(widget, fn, ms=30):
    """拖动改变窗口大小时会连续收到很多 <Configure>：合并成最多每 30 毫秒重画一次，而且宽度没变就不画"""
    state = {"job": None, "w": None}

    def run():
        state["job"] = None
        fn()

    def on_configure(e):
        if e.width == state["w"]:
            return
        state["w"] = e.width
        if state["job"] is None:
            state["job"] = widget.after(ms, run)
    return on_configure


class TitleBar(tk.Canvas):
    """Win98 标题栏：活动 = 纯藏青色，非活动 = 灰色"""

    def __init__(self, master, text, icon=None, height=20):
        tk.Canvas.__init__(self, master, width=100, height=height, highlightthickness=0, bd=0, bg=NAVY)
        self.text, self.icon, self.active, self.right = text, icon, True, ""
        self.bind("<Configure>", throttled(self, self._draw))

    def set(self, text=None, active=None, right=None):
        if text is not None:
            self.text = text
        if right is not None:
            self.right = right                                     # 标题栏右侧的小字（估算功耗）
        if active is not None:
            self.active = active
        self._draw()

    def _draw(self):
        self.delete("all")
        w, h = max(self.winfo_width(), 1), int(self["height"])
        bg, fg = (NAVY, TITLE_FG) if self.active else ((SHADOW, TEXT) if FLAT else (SHADOW, SILVER))
        self.configure(bg=bg)                                      # 纯色背景
        x = 4
        if self.icon:
            self.create_image(x, h // 2, image=self.icon, anchor="w")
            x += self.icon.width() + 4
        self.create_text(x, h // 2, text=self.text, fill=fg, anchor="w", font=self.app_font())
        if self.right:
            self.create_text(w - 5, h // 2, text=self.right, fill=fg, anchor="e", font=self.app_font())

    def app_font(self):
        f = self.option_get("font", "") or "TkDefaultFont"
        try:
            from tkinter import font as tkfont
            bf = tkfont.Font(root=self, font=f)
            bf.configure(weight="bold")
            self._bold = bf                                        # 留引用
            return bf
        except Exception:
            return f


class LightPanel(tk.Frame):
    STATE = ("on", "mode", "bri", "cct", "hue", "sat", "gm", "fan", "fx", "fx_speed", "fx_loop", "px1", "px2", "px3")   # 换主题时要保留的设置

    def __init__(self, master, app, tid, name, rgb, cct_range, rated=None, fan=False, family="T"):
        tk.Frame.__init__(self, master, bg=SILVER, **edge("groove"))        # 和"全部灯"一样的凹缝外框
        self.app, self.tid, self.rgb, self.name, self.cct_range = app, tid, rgb, name, cct_range
        self.rated, self.online = rated, False                     # rated = 额定瓦数（不认识的型号是 None）
        self.battery = None                                        # 电量百分比（灯回报的；没连上就是 None）
        self.title = TitleBar(self, name + L("  -  离线", "  -  offline"))
        self.title.set(active=False)
        self.title.pack(fill="x", padx=1, pady=1)
        self.body = ttk.Frame(self, padding=(8, 6, 8, 8))
        self.body.pack(fill="both", expand=True)
        # 读不回灯的真实状态，所以界面从固定默认值开始：白光、最暖色温、亮度 3%
        self.on = tk.BooleanVar(value=True)
        self.mode = tk.StringVar(value="cct")
        self.bri = tk.IntVar(value=1)
        self.cct = tk.IntVar(value=cct_range[0])
        self.hue = tk.IntVar(value=0)
        self.sat = tk.IntVar(value=25)
        self.gm = tk.IntVar(value=0)

        top = ttk.Frame(self.body)
        top.pack(fill="x")
        Toggle(top, self.on, self.send_power).pack(side="left")
        ttk.Label(top, text=L("开", "On")).pack(side="left", padx=(4, 0))
        self.fan, self.has_fan = tk.BooleanVar(value=True), fan
        if fan:                                  # 灯读不回风扇状态，先按"开着"显示；点一下才发命令
            ttk.Checkbutton(top, text=L("风扇", "Fan"), variable=self.fan, command=self.send_fan, style="Round.TCheckbutton").pack(side="left", padx=(12, 0))
        modes = [("cct", L("白光", "White"))] + ([("hsi", L("彩色", "Colour"))] if rgb else []) + [("fx", L("特效", "Effect"))]
        for i, (value, text) in enumerate(modes):
            ttk.Radiobutton(top, text=text, value=value, variable=self.mode, command=self.send_light
                            ).pack(side="left", padx=(16 if i == 0 else 4, 0))
        # 特效：下拉选名字（"编号 名字"），亮度用下面的亮度滑块
        self.fx, self.fx_speed = tk.IntVar(value=1), tk.IntVar(value=5)
        self.family = family
        names = [L(zh, en) for zh, en, kind, arg in FX[family]]
        fx_box = ttk.Combobox(top, values=names, width=L(17, 22), height=len(names), state="readonly")
        fx_box.pack(side="left", padx=(6, 0))
        fx_box.current(0)
        self.fx.trace("w", lambda *a: fx_box.current(max(0, min(len(names), self.fx.get()) - 1)))   # 换主题恢复设置时同步
        fx_box.bind("<<ComboboxSelected>>", lambda e: (fx_box.selection_clear(), self.fx.set(fx_box.current() + 1), self.start_fx()))
        for text, step in (("◀", -1), ("▶", 1)):          # 上一个 / 下一个特效（到头了绕回去）
            ttk.Button(top, text=text, width=2, style="Step.TButton",
                       command=lambda d=step: (self.fx.set((self.fx.get() - 1 + d) % len(names) + 1), self.start_fx())
                       ).pack(side="left", padx=(2, 0))
        # 闪光灯、闪电、爆炸、烟花可以选"只放一次"还是"循环"；选到别的特效时这个勾选框藏起来
        self.fx_loop = tk.BooleanVar(value=False)
        self.loop_box = ttk.Checkbutton(top, text=L("循环", "Loop"), variable=self.fx_loop, command=self.start_fx,
                                        style="Round.TCheckbutton")
        self.swatch = tk.Canvas(top, width=36, height=18, **edge("sunken"))
        self.swatch.pack(side="right")

        self.rows = {}                           # 模式 → 这个模式下才显示的那几行滑块
        self._slider(L("亮度 %", "Brightness %"), self.bri, 0, 100)
        self._slider(L("色温 K", "CCT K"), self.cct, cct_range[0], cct_range[1], step=100, mode="cct")
        if rgb:
            self._slider(L("品绿 ±", "Green/Mag ±"), self.gm, -50, 50, mode="cct")    # 只有 T60X 支持
            self._slider(L("色相 °", "Hue °"), self.hue, 0, 360, mode="hsi")
            self._slider(L("饱和度 %", "Saturation %"), self.sat, 0, 100, mode="hsi")
        self.speed_slider = self._slider(L("速率", "Speed"), self.fx_speed, 1, 5, mode="fx")
        # 像素特效的三个颜色：点色块，从 8 种预设颜色里选
        self.px1, self.px2, self.px3 = tk.IntVar(value=0), tk.IntVar(value=1), tk.IntVar(value=2)
        prow = ttk.Frame(self.body)
        self.rows["pixel"] = [prow]
        ttk.Label(prow, text=L("颜色", "Colours"), width=L(8, 12)).pack(side="left")
        for text, var in ((L("顶色", "Top"), self.px1), (L("底色", "Bottom"), self.px2), (L("背景", "Background"), self.px3)):
            ttk.Label(prow, text=text).pack(side="left", padx=(6, 4))
            b = tk.Button(prow, width=6, **edge("sunken"), bg=PIXEL_COLOURS[var.get()][1], activebackground=PIXEL_COLOURS[var.get()][1])
            b.pack(side="left", padx=(0, 14))
            menu = tk.Menu(b, tearoff=0)
            for i, (cname, colour) in enumerate(PIXEL_COLOURS):
                menu.add_command(label="  %s  " % cname, background=colour, foreground="#000000", activebackground=colour,
                                 activeforeground="#000000", command=lambda v=var, i=i: (v.set(i), self.start_fx()))
            b.config(command=lambda b=b, m=menu: m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height()))
            var.trace("w", lambda *a, b=b, v=var: b.config(bg=PIXEL_COLOURS[v.get() % 8][1], activebackground=PIXEL_COLOURS[v.get() % 8][1]))
        self.fx.trace("w", lambda *a: self.show_rows())
        self.mode.trace("w", lambda *a: self.show_rows())
        self.show_rows()
        self.update_swatch()
        for v in (self.on, self.bri):
            v.trace("w", lambda *a: self.update_power())           # 开关或亮度一变就重算估算功耗

    def show_rows(self):
        """只显示当前模式用得上的滑块：白光 → 色温/品绿，彩色 → 色相/饱和度，特效 → 亮度和速率（C 系列加色温）"""
        for rows in self.rows.values():
            for row in rows:
                row.pack_forget()
        mode = self.mode.get()
        shown = list(self.rows.get(mode, []))
        if mode == "fx" and not self.rgb:
            shown = self.rows.get("cct", []) + shown     # C 系列的特效可以调色温，所以色温滑块留着
        if mode == "fx" and self.fx_kind() == "pixel":
            shown = shown + self.rows["pixel"]
        for row in shown:
            row.pack(fill="x", pady=2)
        self.fit_speed()

    def fx_kind(self):
        return FX[self.family][max(1, min(len(FX[self.family]), self.fx.get())) - 1][2]

    def fit_speed(self):
        """像素特效的速率只有 3 档，其他特效 5 档：换特效时调整速率滑块的范围"""
        kind = self.fx_kind()
        self.speed_slider.hi = 3 if kind == "pixel" else 5
        if self.fx_speed.get() > self.speed_slider.hi:
            self.fx_speed.set(self.speed_slider.hi)
        self.speed_slider.redraw()
        if kind == "own" and self.mode.get() == "fx":
            self.loop_box.pack(side="left", padx=(10, 0))
        else:
            self.loop_box.pack_forget()

    def watts(self):
        """估算功耗（瓦）：额定功率 × 亮度。离线、型号不认识时返回 None"""
        if self.rated is None or not self.online:
            return None
        return self.rated * self.bri.get() / 100.0 if self.on.get() else 0.0

    def update_power(self):
        w = self.watts()
        parts = []
        if self.online and self.battery is not None:
            # T 系列实测：插着充电线时固定回报 95，充满后 100，拔掉后才是真实电量。C 系列没验证过，直接显示数字
            special = {CHARGING: L("充电中", "Charging"), 100: L("已充满", "Full")} if self.rgb else {}
            parts.append(special.get(self.battery, L("电量 %d%%", "Battery %d%%") % self.battery))
        name = self.name if self.online else self.name + L("  -  离线", "  -  offline")
        if w is not None:
            name += "     %s W" % fmt_w(w)       # 瓦数跟在灯名后面
        self.title.set(text=name, right="   ".join(parts))
        self.app.update_total()

    def _slider(self, label, var, lo, hi, step=1, mode=None):
        row = ttk.Frame(self.body)
        if mode:
            self.rows.setdefault(mode, []).append(row)     # 由 show_rows 决定显示不显示
        else:
            row.pack(fill="x", pady=2)
        ttk.Label(row, text=label, width=L(8, 12)).pack(side="left")
        val = ttk.Label(row, width=6, anchor="e")
        val.pack(side="right")

        def changed(v):
            v = int(round(float(v) / step) * step)
            val.config(text=str(v))
            self.send_light()

        colours = {id(self.hue): lambda h: show_hsi(h, 100),                       # 色相：彩虹
                   id(self.sat): lambda v: show_hsi(self.hue.get(), v),            # 饱和度：白 → 当前色相
                   id(self.cct): show_cct,                                          # 色温：暖 → 冷
                   id(self.gm): lambda g: show_hsi(120 if g < 0 else 300, abs(g) * 1.2)}.get(id(var))   # 品绿：绿 → 白 → 品红
        s = ColorSlider(row, var, lo, hi, step=step, colours=colours, command=changed)
        s.pack(side="left", padx=6)                    # 长度固定（见 ColorSlider），窗口变大时不跟着拉长
        if var is self.hue:
            self.hue.trace("w", lambda *a: self.sat_slider.redraw() if hasattr(self, "sat_slider") else None)
        if var is self.sat:
            self.sat_slider = s
        var.trace("w", lambda *a: val.config(text=str(int(float(var.get())))))   # 预设按钮改值时也刷新数字
        val.config(text=str(var.get()))
        return s

    def set_online(self, online, battery=None):
        self.online, self.battery = online, battery
        self.title.set(active=online)
        self.update_power()

    def update_swatch(self):
        """小色块只表示颜色/色温，不随亮度变暗；关灯时显示灰色"""
        if not self.on.get():
            self.swatch.config(bg=SHADOW)
            return
        if self.mode.get() == "fx":
            self.swatch.config(bg=SILVER)        # 特效在变色，不显示固定颜色
        elif self.mode.get() == "hsi":
            self.swatch.config(bg=show_hsi(self.hue.get(), self.sat.get()))
        else:
            self.swatch.config(bg=show_cct(self.cct.get()))

    def send_power(self):
        self.app.bridge.send((self.tid, "power"), cmd_power(self.tid, self.on.get()))
        self.update_swatch()
        self.app.sync_switch()


    def send_fan(self):
        self.app.bridge.send((self.tid, "fan"), cmd_fan(self.tid, self.fan.get()))
        if not self.fan.get() and self.bri.get() > FAN_OFF_MAX:
            self.send_light()                    # 关风扇后亮度上限 20%：把滑块拉回来并重发

    def start_fx(self):
        self.mode.set("fx")
        self.send_light()

    def send_light(self):
        if self.has_fan and not self.fan.get() and self.bri.get() > FAN_OFF_MAX:
            self.bri.set(FAN_OFF_MAX)            # 风扇关着：亮度最多 20%
        if self.mode.get() == "fx":
            data = cmd_fx(self.tid, self.family, self.fx.get(), self.bri.get(), self.fx_speed.get(), self.cct.get(),
                          self.fx_loop.get(), (self.px1.get(), self.px2.get(), self.px3.get()))
        elif self.mode.get() == "hsi":
            data = cmd_hsi(self.tid, self.hue.get(), self.sat.get(), self.bri.get())
        else:
            data = cmd_cct(self.tid, self.cct.get(), self.bri.get(), self.gm.get())
        self.app.bridge.send((self.tid, "light"), data)
        if not self.on.get():                    # 调光时如果是关着的，顺便打开
            self.on.set(True)
            self.send_power()
        self.update_swatch()



# 配色方案。前几套仿 Win98"显示属性 → 外观"，后两套是现代的扁平风格（没有凸起/凹陷的 3D 边）
# 中文名 → (英文名, 表面, 标题栏/强调色, 高光边, 阴影边/边框, 文字, 最深的边, 输入框底色, 标题栏文字, 是否扁平)
THEMES = {
    "Windows 标准": ("Windows Standard", "#c0c0c0", "#000080", "#ffffff", "#808080", "#000000", "#000000", "#ffffff", "#ffffff", False),
    "暴风雨":       ("Storm",            "#c0c0c0", "#800080", "#ffffff", "#808080", "#000000", "#000000", "#ffffff", "#ffffff", False),
    "沙漠":         ("Desert",           "#d5ccbb", "#008080", "#ffffff", "#a89a85", "#000000", "#4d4636", "#ffffff", "#ffffff", False),
    "玫瑰":         ("Rose",             "#cfafb7", "#9f6070", "#f0dfe3", "#9f6070", "#000000", "#4f2f38", "#ffffff", "#ffffff", False),
    "南瓜":         ("Pumpkin",          "#d8b890", "#a04000", "#f4e4cc", "#987040", "#000000", "#402800", "#fff8e8", "#ffffff", False),
    "夜间":         ("Night",            "#3c3c3c", "#000080", "#707070", "#1c1c1c", "#e0e0e0", "#000000", "#202020", "#ffffff", False),
    "现代浅色":     ("Modern Light",     "#f3f3f3", "#0067c0", "#ffffff", "#c8c8c8", "#1b1b1b", "#9a9a9a", "#ffffff", "#ffffff", True),
    "现代深色":     ("Modern Dark",      "#202020", "#2f6fb5", "#2d2d2d", "#444444", "#f0f0f0", "#6a6a6a", "#2b2b2b", "#ffffff", True),
}
_, SILVER, NAVY, WHITE, SHADOW, TEXT, DARK, FIELD, TITLE_FG, FLAT = THEMES["Windows 标准"]   # 当前方案（换主题时整体替换）


def edge(relief, bd=2):
    """边框参数：Win98 主题用 3D 的凸起/凹陷，扁平主题统一成 1 像素细线"""
    if FLAT:
        return dict(relief="flat", bd=0, highlightthickness=1, highlightbackground=SHADOW, highlightcolor=SHADOW)
    return dict(relief=relief, bd=bd, highlightthickness=0)


def fmt_w(w):
    """瓦数：10 W 以下保留一位小数（1% 亮度时只有零点几瓦）"""
    return "%.1f" % w if w < 10 else "%d" % round(w)

# ---------------------------------------------------------------- 显示用的颜色
def hexrgb(r, g, b):
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def show_hsi(hue, sat):
    """彩色在屏幕上显示得鲜艳一点：饱和度 0~100 映射成 0.35~1（灯实际收到的值不变）"""
    return hexrgb(*colorsys.hsv_to_rgb((hue % 360) / 360.0, 0.35 + 0.65 * sat / 100.0, 1))


def show_cct(kelvin):
    """白光显示得淡一点：色温颜色往白色靠一半，免得 2500K 看起来太黄"""
    return hexrgb(*[1 - (1 - c) * 0.5 for c in kelvin_rgb(kelvin)])


class ColorSlider(tk.Canvas):
    """Win98 风格的滑块（凹槽 + 凸起的滑钮），凹槽里可以画渐变颜色，比如色相彩虹"""
    INSET, TRACK_H, THUMB_W, THUMB_H = 16, 8, 11, 20      # 左右留 16 像素，0° 的红色预设块才能正好对准刻度

    def __init__(self, master, var, lo, hi, step=1, colours=None, command=None, inset=None):
        tk.Canvas.__init__(self, master, width=540, height=self.THUMB_H + 2, highlightthickness=0, bd=0, bg=SILVER)
        self.var, self.lo, self.hi, self.step, self.colours, self.command = var, lo, hi, step, colours, command
        if inset is not None:
            self.INSET = inset
        self.bind("<Configure>", throttled(self, self.redraw))
        self.bind("<Button-1>", self._drag)
        self.bind("<B1-Motion>", self._drag)
        var.trace("w", lambda *a: self._draw_thumb())

    def x_of(self, v):
        w = self.winfo_width() - 2 * self.INSET
        return self.INSET + (float(v) - self.lo) / (self.hi - self.lo) * max(w, 1)

    def _drag(self, e):
        w = max(self.winfo_width() - 2 * self.INSET, 1)
        v = self.lo + (e.x - self.INSET) / w * (self.hi - self.lo)
        v = int(round(max(self.lo, min(self.hi, v)) / self.step) * self.step)
        if v != self.var.get():
            self.var.set(v)
            if self.command:
                self.command(v)

    def redraw(self):
        self.delete("track")
        w, cy = self.winfo_width(), (self.THUMB_H + 2) // 2
        x0, x1 = self.INSET, w - self.INSET
        y0, y1 = cy - self.TRACK_H // 2, cy + self.TRACK_H // 2
        if self.colours:                                           # 渐变：每 3 像素一段
            for x in range(x0, x1, 3):
                f = (x - x0) / max(x1 - x0, 1)
                c = self.colours(self.lo + f * (self.hi - self.lo))
                self.create_rectangle(x, y0, min(x + 3, x1), y1, fill=c, outline=c, tags="track")
        else:
            self.create_rectangle(x0, y0, x1, y1, fill=SILVER, outline=SILVER, tags="track")
        if FLAT:
            self.create_rectangle(x0, y0, x1, y1, outline=SHADOW, tags="track")
        else:                                                      # 凹槽的 3D 边：左上深、右下浅
            self.create_line(x0, y1, x0, y0, x1, y0, fill=SHADOW, tags="track")
            self.create_line(x0 + 1, y1 - 1, x0 + 1, y0 + 1, x1 - 1, y0 + 1, fill=DARK, tags="track")
            self.create_line(x0, y1, x1, y1, x1, y0, fill=WHITE, tags="track")
        self._draw_thumb()

    def _draw_thumb(self):
        self.delete("thumb")
        try:
            x = self.x_of(self.var.get())
        except (tk.TclError, ValueError):
            return
        if FLAT:                                                   # 扁平主题：圆形滑钮
            cy, rad = (self.THUMB_H + 2) // 2, 8
            self.create_oval(x - rad, cy - rad, x + rad, cy + rad, fill=FIELD, outline=DARK, tags="thumb")
            self.create_oval(x - 4, cy - 4, x + 4, cy + 4, fill=NAVY, outline=NAVY, tags="thumb")
            return
        l, r, t, b = int(x - self.THUMB_W // 2), int(x + self.THUMB_W // 2), 1, self.THUMB_H
        self.create_rectangle(l, t, r, b, fill=SILVER, outline=SILVER, tags="thumb")
        self.create_line(l, b, l, t, r, t, fill=WHITE, tags="thumb")             # 凸起：左上白
        self.create_line(l + 1, b - 1, r - 1, b - 1, r - 1, t + 1, fill=SHADOW, tags="thumb")
        self.create_line(l, b, r, b, r, t - 1, fill=DARK, tags="thumb")       # 右下黑


class HuePresets(ColorSlider):
    """一排颜色预设，铺满下面色相滑块的整条轨道：每个按钮正好盖住滑块上以它为中心的那一段色相"""

    def __init__(self, master, presets, sat, command, lo=0, hi=360):
        tk.Canvas.__init__(self, master, width=120, height=24, highlightthickness=0, bd=0, bg=SILVER)
        self.lo, self.hi, self.presets, self.sat, self.command = lo, hi, presets, sat, command
        self.half = (hi - lo) / len(presets) / 2                    # 每个按钮管的色相范围的一半
        self.bind("<Configure>", throttled(self, self.redraw))
        self.bind("<Button-1>", self._click)

    def _cells(self):
        gap = 2                                                     # 相邻按钮之间留 4 像素
        cells = [(h, self.x_of(h - self.half) + (gap if i else 0), self.x_of(h + self.half) - (gap if i < len(self.presets) - 1 else 0))
                 for i, h in enumerate(self.presets)]
        return cells, None

    def redraw(self):
        self.delete("all")
        cells, size = self._cells()
        w = self.winfo_width()
        for i, (h, l, r) in enumerate(cells):
            l, r = int(round(l)), int(round(r))
            c = show_hsi(h, self.sat())
            self.create_rectangle(l, 2, r, 22, fill=c, outline=c)
            if FLAT:
                self.create_rectangle(l, 2, r, 22, outline=SHADOW)
                continue
            self.create_line(l, 22, l, 2, r, 2, fill=WHITE)            # 凸起的按钮边
            self.create_line(l, 22, r, 22, r, 1, fill=DARK)
            self.create_line(l + 1, 21, r - 1, 21, r - 1, 3, fill=SHADOW)

    def _click(self, e):
        cells, size = self._cells()
        h = min(cells, key=lambda c: abs((c[1] + c[2]) / 2 - e.x))[0]
        self.command(h)


def ui_font(root):
    """中文 Win98 的界面字体是宋体 9 号；没有宋体就用系统里能显示中文的字体"""
    from tkinter import font as tkfont
    fams = set(tkfont.families(root))
    modern = ("Microsoft YaHei UI", "Segoe UI", "Noto Sans CJK SC", "WenQuanYi Micro Hei")
    retro = ("SimSun", "NSimSun", "宋体", "MS Sans Serif", "Noto Sans CJK SC", "WenQuanYi Micro Hei")
    for f in (modern if FLAT else retro):
        if f in fams:
            return (f, 9)
    return ("TkDefaultFont", 9)


def apply_win98_style(root):
    font = ui_font(root)
    st = ttk.Style(root)
    st.theme_use(("clam" if FLAT else "alt") if "alt" in st.theme_names() else "classic")   # alt = Tk 自带的仿 Win95 主题
    root.configure(bg=SILVER)
    root.option_add("*Font", font)
    st.configure(".", background=SILVER, foreground=TEXT, font=font,
                 troughcolor=SILVER, selectbackground=NAVY, selectforeground=TITLE_FG,
                 lightcolor=WHITE, darkcolor=SHADOW, bordercolor=SHADOW, focuscolor=TEXT)
    root.option_add("*TCombobox*Listbox.background", FIELD)       # 下拉列表弹出来的那一块
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", NAVY)
    root.option_add("*TCombobox*Listbox.selectForeground", TITLE_FG)
    st.configure("TCombobox", fieldbackground=FIELD, foreground=TEXT, background=SILVER, arrowcolor=TEXT)
    st.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
           selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
    st.configure("TButton", padding=(6, 2), relief="raised", borderwidth=2, background=SILVER)
    st.map("TButton", relief=[("pressed", "sunken")], background=[("active", SILVER)])
    st.configure("TLabelframe", relief="groove", borderwidth=2, background=SILVER)
    st.configure("TLabelframe.Label", background=SILVER, font=font)
    for w in ("TCheckbutton", "TRadiobutton"):
        st.configure(w, background=SILVER, foreground=TEXT, indicatorcolor=FIELD, shadecolor=SHADOW, lightcolor=WHITE)
        st.map(w, indicatorcolor=[("pressed", SILVER), ("disabled", SILVER)])
    st.map("TCheckbutton", background=[("active", SILVER)])
    st.map("TRadiobutton", background=[("active", SILVER)])
    if FLAT:                                                       # 扁平主题：去掉 3D 边，统一成细边框
        st.configure(".", lightcolor=SILVER, darkcolor=SILVER, bordercolor=SHADOW)
        st.configure("TButton", relief="flat", borderwidth=1, background=FIELD, padding=(8, 3))
        st.map("TButton", relief=[("pressed", "flat")], background=[("pressed", SHADOW), ("active", WHITE)])
        st.configure("TLabelframe", relief="solid", borderwidth=1, bordercolor=SHADOW, lightcolor=SHADOW, darkcolor=SHADOW)
        for w in ("TCheckbutton", "TRadiobutton"):
            st.configure(w, indicatorcolor=FIELD, upperbordercolor=DARK, lowerbordercolor=DARK,
                         indicatorforeground=TEXT, indicatorbackground=FIELD)
            st.map(w, indicatorcolor=[("selected", FIELD)], indicatorbackground=[("selected", FIELD)])
        st.configure("TCombobox", bordercolor=SHADOW, lightcolor=FIELD, darkcolor=FIELD)
    st.layout("Round.TCheckbutton", st.layout("TRadiobutton"))     # 圆形的勾选框：借用单选按钮的圆点
    st.configure("Step.TButton", padding=(1, 1))
    st.configure("Horizontal.TScale", background=SILVER, troughcolor=SILVER, sliderrelief="raised",
                 borderwidth=2, sliderthickness=14, sliderlength=11)
    return font


class Toggle(tk.Canvas):
    """左右拨动的小开关。Win98 主题：凹槽里一个凸起的方钮；扁平主题：圆角药丸形"""
    W, H = 34, 18

    def __init__(self, master, var, command=None):
        tk.Canvas.__init__(self, master, width=self.W, height=self.H, highlightthickness=0, bd=0, bg=SILVER, cursor="hand2")
        self.var, self.command = var, command
        self.bind("<Button-1>", self._click)
        var.trace("w", lambda *a: self.winfo_exists() and self.redraw())
        self.redraw()

    def _click(self, e):
        self.var.set(not self.var.get())
        if self.command:
            self.command()

    def redraw(self):
        self.delete("all")
        on, w, h = bool(self.var.get()), self.W, self.H
        if FLAT:
            fill = NAVY if on else SHADOW
            self.create_oval(0, 0, h, h, fill=fill, outline=fill)
            self.create_oval(w - h - 1, 0, w - 1, h, fill=fill, outline=fill)
            self.create_rectangle(h // 2, 0, w - h // 2 - 1, h, fill=fill, outline=fill)
            x = w - h + 2 if on else 3
            self.create_oval(x, 3, x + h - 6, h - 3, fill="#ffffff", outline="#ffffff")
            return
        fill = NAVY if on else FIELD                               # 凹槽：开 = 标题栏的颜色
        self.create_rectangle(0, 0, w - 1, h - 1, fill=fill, outline=fill)
        self.create_line(0, h - 1, 0, 0, w - 1, 0, fill=SHADOW)
        self.create_line(1, h - 2, 1, 1, w - 2, 1, fill=DARK)
        self.create_line(0, h - 1, w - 1, h - 1, w - 1, 0, fill=WHITE)
        l = w - 16 if on else 2                                    # 凸起的方钮
        r, t, b = l + 13, 2, h - 3
        self.create_rectangle(l, t, r, b, fill=SILVER, outline=SILVER)
        self.create_line(l, b, l, t, r, t, fill=WHITE)
        self.create_line(l + 1, b - 1, r - 1, b - 1, r - 1, t + 1, fill=SHADOW)
        self.create_line(l, b, r, b, r, t - 1, fill=DARK)


class ToggleSwitch(tk.Button):
    """Win98 风格的"按下去会卡住"的开关按钮：开 = 凹下去，关 = 凸起来"""

    def __init__(self, master, command=None, value=True, scale=1.0):
        tk.Button.__init__(self, master, width=5, height=2, bd=2, bg=SILVER, activebackground=SILVER,
                           highlightthickness=0, command=self._click)
        self.cmd, self.value = command, value
        self._draw()

    def _draw(self):
        self.config(text=L("全部\n开", "All\non") if self.value else L("全部\n关", "All\noff"))
        if FLAT:
            self.config(relief="flat", bd=0, bg=NAVY if self.value else FIELD, fg=TITLE_FG if self.value else TEXT,
                        activebackground=NAVY if self.value else FIELD, highlightthickness=1, highlightbackground=SHADOW)
        else:
            self.config(relief="sunken" if self.value else "raised", fg=TEXT if self.value else SHADOW)

    def set(self, value, animate=True):
        if value != self.value:
            self.value = value
            self._draw()

    def _click(self):
        self.set(not self.value)
        if self.cmd:
            self.cmd(self.value)



def title_button_look():
    """标题栏上的小按钮的外观：Win98 是凸起的灰按钮，扁平主题是和标题栏同色的平按钮"""
    if FLAT:
        return dict(bd=0, relief="flat", bg=NAVY, fg=TITLE_FG, activebackground=DARK, activeforeground=TITLE_FG,
                    highlightthickness=0)
    return dict(bd=2, relief="raised", bg=SILVER, fg=TEXT, activebackground=SILVER, activeforeground=TEXT,
                highlightthickness=0)


class Win98Chrome:
    """去掉系统标题栏，用自己画的 Win98 标题栏：拖动移动、双击最大化、_ □ × 三个按钮、失去焦点变灰"""

    def __init__(self, root, bar):
        self.root, self.normal_geom = root, None
        root.overrideredirect(True)                                  # 去掉系统标题栏和边框
        self.attach(bar)
        # 焦点在窗口内部控件之间移动也会触发 FocusOut，所以稍等一下再看整个程序还有没有焦点
        sync = lambda e: root.after(20, lambda: self.bar.winfo_exists() and self.bar.set(active=root.focus_get() is not None))
        root.bind("<FocusIn>", sync, add="+")
        root.bind("<FocusOut>", sync, add="+")
        root.bind("<Map>", self._on_map, add="+")
        root.after(50, self._show_in_taskbar)

    def attach(self, bar, extras=()):
        """把窗口按钮和拖动功能装到一条标题栏上（换主题重建界面时会再调用一次）。
        extras 是要一起放在标题栏右侧的其他按钮（日志 / 主题 / 语言），排在最小化按钮左边"""
        root, self.bar, self.extras = self.root, bar, list(extras)
        glyph = ("Marlett", 11) if "Marlett" in tkfont_families(root) and not FLAT else None   # Win98 按钮上的符号就是这个字体
        specs = (("0", "_", self.minimize), ("r", "×", root.destroy))    # 窗口大小固定，所以没有最大化按钮
        self.buttons = []
        for marlett, text, cmd in specs:
            b = tk.Button(bar, text=marlett if glyph else text, font=glyph or ("TkDefaultFont", 11, "bold"),
                          width=2, height=1, padx=0, pady=0, command=cmd, **title_button_look())
            self.buttons.append(b)
        self.glyph = glyph
        bar.bind("<Configure>", self._place, add="+")
        bar.bind("<ButtonPress-1>", self._start)
        bar.bind("<B1-Motion>", self._move)

    def _place(self, e=None):
        w, h = self.bar.winfo_width(), int(self.bar["height"])
        x = w - 3
        for i, b in enumerate(reversed(self.buttons)):
            bw, bh = 26, h - 6
            x -= bw + (2 if i == 0 else 0)                        # 关闭按钮和另外两个之间多空 2 像素
            b.place(x=x, y=2, width=bw, height=bh)
        x -= 2
        for b in reversed(self.extras):                           # 齿轮（菜单）按钮：和最小化、关闭一样大，排在一起
            x -= 26
            b.place(x=x, y=2, width=26, height=h - 6)

    def _start(self, e):
        self._dx, self._dy = e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y()

    def _move(self, e):
        if self.normal_geom:                                         # 最大化时拖动就先还原
            return
        self.root.geometry("+%d+%d" % (e.x_root - self._dx, e.y_root - self._dy))

    def hwnd(self):
        import ctypes
        return ctypes.windll.user32.GetParent(self.root.winfo_id())

    def _show_in_taskbar(self):
        """没有系统标题栏的窗口默认不在任务栏出现；Windows 上把它重新标成普通应用窗口"""
        try:
            import ctypes
            GWL_EXSTYLE, WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = -20, 0x40000, 0x80
            u = ctypes.windll.user32
            h = self.hwnd()
            u.SetWindowLongW(h, GWL_EXSTYLE, (u.GetWindowLongW(h, GWL_EXSTYLE) & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW)
            self.root.withdraw()
            self.root.after(10, self.root.deiconify)
        except Exception:
            pass                                                     # 非 Windows：跳过

    def minimize(self):
        try:
            import ctypes
            ctypes.windll.user32.ShowWindow(self.hwnd(), 6)          # SW_MINIMIZE
        except Exception:                                            # 非 Windows：临时恢复系统边框再最小化
            self.root.overrideredirect(False)
            self.root.iconify()

    def _on_map(self, e=None):
        if not self.root.overrideredirect():
            self.root.after(10, lambda: self.root.overrideredirect(True))

    def toggle_max(self):
        if self.normal_geom:
            self.root.geometry(self.normal_geom)
            self.normal_geom = None
            self.max_btn.config(text="1" if self.glyph else "□")
        else:
            self.normal_geom = self.root.geometry()
            x, y, w, h = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
            try:                                                     # Windows：不盖住任务栏
                import ctypes, ctypes.wintypes
                rect = ctypes.wintypes.RECT()
                ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(rect), 0)   # SPI_GETWORKAREA
                x, y, w, h = rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top
            except Exception:
                pass
            self.root.geometry("%dx%d+%d+%d" % (w, h, x, y))
            self.max_btn.config(text="2" if self.glyph else "❐")


def tkfont_families(root):
    from tkinter import font as tkfont
    return set(tkfont.families(root))

class App:
    def __init__(self, root):
        self.root = root
        global LANG
        global _, SILVER, NAVY, WHITE, SHADOW, TEXT, DARK, FIELD, TITLE_FG, FLAT
        prefs = load_prefs()
        LANG = prefs.get("lang") if prefs.get("lang") in ("zh", "en") else system_lang()
        theme = prefs.get("theme") if prefs.get("theme") in THEMES else "Windows 标准"
        _, SILVER, NAVY, WHITE, SHADOW, TEXT, DARK, FIELD, TITLE_FG, FLAT = THEMES[theme]
        root.title(L("SIRUI 灯控", "SIRUI Lights"))
        root.minsize(780, 0)                     # 太窄的话红、橙、黄几个预设色块会挤在一起
        self.ui_queue = queue.Queue()
        self.bridge = Bridge(self.ui_queue)
        self.synced = set()                      # 已经同步过初始状态的灯
        self.log_shown = False
        self.log_lines = []                      # 日志原文（时间, 文字），换语言/主题时重新显示
        self.theme, self.chrome, self.last_link = theme, None, None
        self.build()
        root.after(100, self.poll)

    def set_lang(self, lang):
        global LANG
        LANG = lang
        self.root.title(L("SIRUI 灯控", "SIRUI Lights"))
        self.set_theme(None)                     # 借换主题的流程把界面按新语言重建一遍

    def set_theme(self, name):
        """换配色方案：记下每盏灯面板上的设置，整个界面按新颜色重建，再把设置填回去（不会给灯重发命令）"""
        global SILVER, NAVY, WHITE, SHADOW, TEXT, DARK, FIELD, TITLE_FG, FLAT
        _, SILVER, NAVY, WHITE, SHADOW, TEXT, DARK, FIELD, TITLE_FG, FLAT = THEMES[name or self.theme]
        self.theme = name or self.theme
        save_prefs(theme=self.theme, lang=LANG)
        keep = [(p.tid, p.info, {k: getattr(p, k).get() for k in LightPanel.STATE}) for p in self.panels]
        log_shown = self.log_shown
        self.win.destroy()
        self.log_shown = False
        self.build()
        self.add_panels({tid: info for tid, info, _ in keep}, quiet=True)
        for p in self.panels:
            for k, v in next(st for tid, _, st in keep if tid == p.tid).items():
                getattr(p, k).set(v)
            p.update_swatch()
        for stamp, text in self.log_lines[-200:]:              # 日志按当前语言重新填回去
            self._show_log_line(stamp, text)
        if log_shown:
            self.toggle_log()
        if self.bridge.paused:
            self.btn.config(text=L("连接", "Connect"))
        if self.last_link:
            self.show_link(self.last_link)
        self.sync_switch()

    def build(self):
        root = self.root
        font = apply_win98_style(root)
        self.win = tk.Frame(root, bg=SILVER, **edge("raised"))         # Win98 窗口的凸起外框
        self.win.pack(fill="both", expand=True)

        # 底部状态栏（Win98 风格：一排凹下去的小格子），先 pack 到最底下
        bar = ttk.Frame(self.win, padding=(2, 2, 2, 2))
        bar.pack(side="bottom", fill="x")
        cell = tk.Frame(bar, bg=SILVER, **edge("sunken", 1))         # 凹下去的状态格
        cell.pack(side="left", fill="x", expand=True)
        self.dot = tk.Canvas(cell, width=10, height=10, highlightthickness=0, bg=SILVER)
        self.dot.pack(side="left", padx=(4, 2))
        self.status = ttk.Label(cell, text=L("未连接", "Not connected"))
        self.status.pack(side="left", padx=2)
        self.btn = ttk.Button(bar, text=L("断开", "Disconnect"), command=self.toggle)
        self.btn.pack(side="right", padx=(4, 0))
        pcell = tk.Frame(bar, bg=SILVER, **edge("sunken", 1))        # 第二个状态格：估算总功耗
        pcell.pack(side="right", fill="y", padx=(2, 0))
        self.total = ttk.Label(pcell, text="", width=14, anchor="center")
        self.total.pack(side="left", padx=2)
        self._set_dot(False)

        # 顶部：Win98 风格的蓝色标题条
        try:
            self.small_icon = tk.PhotoImage(data=ICON_PNG_32).subsample(2)    # 16×16
        except tk.TclError:
            self.small_icon = None
        self.banner = TitleBar(self.win, L("SIRUI 灯控", "SIRUI Lights"), icon=self.small_icon, height=28)
        self.banner.pack(side="top", fill="x", padx=1, pady=(1, 0))
        # 标题栏右上角：日志 / 主题 / 语言
        look = dict(title_button_look(), font=font, padx=6, pady=0)
        menu_kw = dict(tearoff=0, bg=SILVER, fg=TEXT, activebackground=NAVY, activeforeground=TITLE_FG)
        menu = tk.Menu(root, **menu_kw)
        menu.add_command(label=L("隐藏日志", "Hide log") if self.log_shown else L("显示日志", "Show log"),
                         command=self.toggle_log)
        theme_menu = tk.Menu(menu, **menu_kw)
        for name, spec in THEMES.items():
            theme_menu.add_command(label=("● " if name == self.theme else "    ") + L(name, spec[0]),
                                   command=lambda n=name: self.set_theme(n))
        menu.add_cascade(label=L("主题", "Theme"), menu=theme_menu)
        lang_menu = tk.Menu(menu, **menu_kw)
        for code, label in (("zh", "中文"), ("en", "English")):
            lang_menu.add_command(label=("● " if code == LANG else "    ") + label, command=lambda c=code: self.set_lang(c))
        menu.add_cascade(label=L("语言", "Language"), menu=lang_menu)
        self.menu = menu
        fams = tkfont_families(root)
        gear_font = next(((f, 10) for f in ("Segoe UI Symbol", "Segoe UI Emoji", "DejaVu Sans") if f in fams), font)
        mb = tk.Button(self.banner, text="\u2699", **dict(look, font=gear_font, padx=0))   # ⚙
        mb.config(command=lambda: menu.tk_popup(mb.winfo_rootx(), mb.winfo_rooty() + mb.winfo_height()))
        extras = (mb,)
        if self.chrome is None:
            self.chrome = Win98Chrome(root, self.banner)             # 用这条蓝色标题栏代替系统标题栏
        self.chrome.attach(self.banner, extras)

        allf = ttk.LabelFrame(self.win, text=L("全部灯", "All lights"), padding=10)
        allf.pack(fill="x", padx=10, pady=(10, 0))
        scale = root.winfo_fpixels("1i") / 96.0                   # 高分屏下开关跟着放大
        sw = ttk.Frame(allf)
        sw.grid(row=0, column=0, rowspan=6, sticky="nw", padx=(0, 14))
        self.master_switch = ToggleSwitch(sw, command=self.all_power, value=True, scale=scale)
        self.master_switch.pack()

        rows = ((L("色温", "CCT"), [("%dK" % k, lambda k=k: self.all_cct(k)) for k in (2500, 3200, 5600, 6500)]),     # 只改色温
                (L("亮度", "Brightness"), [("%d%%" % b, lambda b=b: self.all_brightness(b)) for b in (1, 4, 10, 30, 70, 100)]))  # 只改亮度
        for r, (label, buttons) in enumerate(rows):
            ttk.Label(allf, text=label).grid(row=r, column=1, sticky="w", padx=(0, 8), pady=3)
            strip = ttk.Frame(allf)                                       # 每行一条，两条一样宽
            strip.grid(row=r, column=2, sticky="ew", pady=3)
            for c, (text, cmd) in enumerate(buttons):
                ttk.Button(strip, text=text, width=4, command=cmd).grid(row=0, column=c, sticky="ew", padx=2)
                strip.columnconfigure(c, weight=1, uniform="r%d" % r)    # 同一行的按钮平分宽度
        allf.columnconfigure(2, minsize=540)      # 固定宽度：按钮、色块、滑块上下对齐，窗口变大时不跟着拉长

        # 彩色：一排颜色预设 + 色相/饱和度滑块，作用于所有能调彩色的灯（C 系列只有白光，不受影响）
        ttk.Label(allf, text=L("彩色", "Colour")).grid(row=2, column=1, sticky="w", padx=(0, 8), pady=3)
        self.all_hue, self.all_sat = tk.IntVar(value=0), tk.IntVar(value=25)
        presets = list(range(0, 360, 60))                         # 红 黄 绿 青 蓝 品红
        # 这一行的色相滑块从 -30° 走到 330°（绕一圈），这样 6 个按钮能铺满整条轨道，
        # 而且每个按钮正好盖在以它的纯色为中心的那 60° 上；显示的数字仍然是 0~359
        self.hue_presets = HuePresets(allf, presets, sat=lambda: self.all_sat.get(),
                                      command=lambda h: self.all_colour(h, 25), lo=-30, hi=330)
        self.hue_presets.grid(row=2, column=2, sticky="ew", pady=(3, 0))
        sliders = {}
        for r, (label, var, lo, hi, colours) in enumerate((
                (L("色相 °", "Hue °"), self.all_hue, -30, 330, lambda h: show_hsi(h, 100)),
                (L("饱和度 %", "Saturation %"), self.all_sat, 0, 100, lambda v: show_hsi(self.all_hue.get(), v))), start=3):
            ttk.Label(allf, text=label).grid(row=r, column=1, sticky="w", padx=(0, 8), pady=2)
            val = ttk.Label(allf, width=5, anchor="e", text=str(var.get()))
            val.grid(row=r, column=3, sticky="e")
            var.trace("w", lambda *a, var=var, val=val: val.config(text=str(int(float(var.get())) % 360)))
            sliders[r] = ColorSlider(allf, var, lo, hi, colours=colours,
                                     command=lambda v: self.all_colour(self.all_hue.get(), self.all_sat.get()))
            sliders[r].grid(row=r, column=2, sticky="ew", pady=2)
        # 换色相时饱和度滑块的颜色跟着变；换饱和度时预设色块的深浅跟着变
        self.all_hue.trace("w", lambda *a: sliders[4].redraw())
        # 特效：只列出每种灯都有的那几个（按名字对）
        shared = [e for e in FX["T"] if all(any(x[0] == e[0] for x in fam) for fam in FX.values())]
        ttk.Label(allf, text=L("特效", "Effect")).grid(row=5, column=1, sticky="w", padx=(0, 8), pady=(6, 0))
        fxrow = ttk.Frame(allf)
        fxrow.grid(row=5, column=2, sticky="w", pady=(6, 0))
        box = ttk.Combobox(fxrow, values=[L(e[0], e[1]) for e in shared], width=L(14, 22), state="readonly")
        box.pack(side="left")
        box.set(L("选一个 …", "Choose …"))
        box.bind("<<ComboboxSelected>>", lambda e: (box.selection_clear(), self.all_fx(shared[box.current()][0])))

        def step(d):
            box.current((box.current() + d) % len(shared) if box.current() >= 0 else 0)
            self.all_fx(shared[box.current()][0])
        for text, d in (("◀", -1), ("▶", 1)):
            ttk.Button(fxrow, text=text, width=2, style="Step.TButton", command=lambda d=d: step(d)).pack(side="left", padx=(2, 0))
        self.all_sat.trace("w", lambda *a: self.hue_presets.redraw())

        self.panels = []
        self.grid = ttk.Frame(self.win, padding=10)
        self.grid.pack(fill="both", expand=True)
        self.grid.columnconfigure(0, weight=1)                     # 灯面板排成一列，和"全部灯"一样宽
        self.empty = ttk.Label(self.grid, text=L("还没有发现灯 —— 打开灯、关掉手机上的 SIRUI app，稍等几秒",
                                                   "No lights found yet. Turn the lights on, close the SIRUI phone app and wait a few seconds"), anchor="center")
        self.empty.grid(row=0, column=0, pady=30)

        self.log = tk.Text(self.win, height=6, state="disabled", font=font, bg=FIELD, fg=TEXT, **edge("sunken"))
        # 日志默认不显示（不 pack），点状态栏上的"显示日志"才出来

    def _set_dot(self, ok):
        self.dot.delete("all")
        # Win98 风格的小指示灯：带凹边的方块，绿 = 已连接，红 = 未连接
        self.dot.create_rectangle(0, 0, 9, 9, fill="#00c000" if ok else "#c00000", outline=SHADOW)
        if not FLAT:
            self.dot.create_line(1, 9, 9, 9, 9, 0, fill=WHITE)

    def toggle(self):
        if self.bridge.paused:
            self.bridge.set_paused(False)
            self.btn.config(text=L("断开", "Disconnect"))
        else:
            self.bridge.set_paused(True)          # 断开并停止自动连接，好让手机 app 能连上
            self.btn.config(text=L("连接", "Connect"))

    def add_panels(self, lights, quiet=False):
        """扫描到新灯就加一个面板，并按型号、ID 重新排列"""
        for p in list(self.panels):
            if p.tid in lights and lights[p.tid] != p.info:       # 后来才读到灯名：型号变了，换一个对应的面板
                self.panels.remove(p)
                self.synced.discard(p.tid)
                p.destroy()
        new = [t for t in lights if t not in {p.tid for p in self.panels}]
        if not new:
            return
        for tid in new:
            info = lights[tid]
            fam = FAMILIES.get(info["family"], FAMILIES["T"])
            name = "%s (%s)" % (info["model"], tid.upper())
            p = LightPanel(self.grid, self, tid, name, fam["rgb"], fam["cct"], rated=RATED_W.get(info["model"]),
                           fan=fam.get("fan", False), family=info["family"] if info["family"] in FX else "T")
            p.info = dict(info)
            self.panels.append(p)
            if not quiet:
                self.write_log("发现 %s" % name.replace(" (", "-").rstrip(")"))
        self.panels.sort(key=lambda p: (p.name, p.tid))
        self.empty.grid_remove()
        for i, p in enumerate(self.panels):
            p.grid(row=i, column=0, sticky="ew", pady=4)

    def show_link(self, st):
        self.last_link = st
        self.add_panels(st.get("lights", {}))
        on, batt = st["online"], st.get("battery", {})
        for p in self.panels:
            p.set_online(bool(on.get(p.tid)), batt.get(p.tid))
            if on.get(p.tid) and p.tid not in self.synced:
                # 本次运行里第一次连上这盏灯：把界面当前的状态发过去（刚加的面板就是最暖色温 + 1%），
                # 之后切换中转灯不会再重发，免得把你调过的设置覆盖掉
                self.synced.add(p.tid)
                p.send_power()
                p.send_light()
        if st.get("paused"):
            text, ok = L("已断开（点「连接」恢复）", "Disconnected (click Connect to resume)"), False
        elif st["hub"] is None:
            text, ok = L("正在寻找附近的 SIRUI 灯 …", "Looking for SIRUI lights nearby …"), False
        else:
            n = sum(1 for p in self.panels if on.get(p.tid))
            text, ok = L("已连接，可控制 %d / %d 盏", "Connected: %d of %d lights reachable") % (n, len(self.panels)), True
        self.status.config(text=text)
        self._set_dot(ok)

    def update_total(self):
        """状态栏里的估算总功耗 = 所有在线灯的估算功耗之和"""
        if not hasattr(self, "total") or not hasattr(self, "panels"):
            return
        ws = [w for w in (p.watts() for p in self.panels) if w is not None]
        self.total.config(text=L("功耗 %s W", "Power %s W") % fmt_w(sum(ws)) if ws else "")

    def all_power(self, on):
        for p in self.panels:
            p.on.set(on)
            p.send_power()

    def sync_switch(self):
        """任意一盏灯开着，总开关就显示为开"""
        if hasattr(self, "master_switch") and hasattr(self, "panels"):
            self.master_switch.set(any(p.on.get() for p in self.panels))

    def all_brightness(self, bri):
        for p in self.panels:
            p.bri.set(bri)
            p.send_light()                       # 按各自当前模式重发（白光或彩色），只是亮度变了

    def all_fx(self, zh_name):
        """批量特效：每盏灯切到自己列表里同名的那个特效（各自亮度、速率不变）"""
        for p in self.panels:
            for n, e in enumerate(FX[p.family], start=1):
                if e[0] == zh_name:
                    p.fx.set(n)
                    p.start_fx()

    def all_colour(self, hue, sat):
        """批量彩色：所有能调彩色的灯切到彩色模式，设成同一个色相/饱和度（各自亮度不变）"""
        hue, sat = int(round(float(hue))) % 360, int(round(float(sat)))
        self.all_hue.set(hue - 360 if hue > 330 else hue)          # 全部灯的色相滑块范围是 -30~330
        self.all_sat.set(sat)
        for p in self.panels:
            if p.rgb:
                p.mode.set("hsi")
                p.hue.set(hue)
                p.sat.set(sat)
                p.send_light()

    def toggle_log(self):
        self.log_shown = not self.log_shown
        self.menu.entryconfigure(0, label=L("隐藏日志", "Hide log") if self.log_shown else L("显示日志", "Show log"))
        if not self.log_shown:
            self.log.pack_forget()
        else:
            self.log.pack(fill="x", padx=10, pady=(0, 6), after=self.grid)   # 放回灯面板下面

    def all_cct(self, kelvin):
        for p in self.panels:
            lo, hi = p.cct_range
            p.mode.set("cct")                    # 彩色模式的灯切回白光
            p.cct.set(max(lo, min(hi, kelvin)))
            p.send_light()

    def write_log(self, text):
        self.log_lines.append((datetime.datetime.now().strftime("%H:%M:%S"), text))
        del self.log_lines[:-500]
        self._show_log_line(*self.log_lines[-1])

    def _show_log_line(self, stamp, text):
        if LANG == "en":
            for pat, to in LOG_EN:
                text = re.sub(pat, to, text)
        self._append_log("%s  %s" % (stamp, text))

    def _append_log(self, line):
        self.log.config(state="normal")
        self.log.insert("end", line + "\n")
        self.log.see("end")
        self.log.config(state="disabled")

    def poll(self):
        try:
            while True:
                msg = self.ui_queue.get_nowait()
                if msg[0] == "link":
                    self.show_link(msg[1])
                else:
                    self.write_log(msg[1])
        except queue.Empty:
            pass
        self.root.after(100, self.poll)


def main():
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)  # 高分屏下文字不发糊（要在创建窗口前设置）
    except Exception:
        pass
    root = tk.Tk()
    try:
        icons = [tk.PhotoImage(data=ICON_PNG_64), tk.PhotoImage(data=ICON_PNG_32)]
        root.iconphoto(True, *icons)             # 设置窗口和任务栏图标
        root._icons = icons                      # 留个引用，防止图片被回收
    except tk.TclError:
        pass
    App(root)
    root.mainloop()


if __name__ == "__main__":
    main()
