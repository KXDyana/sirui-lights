"""SIRUI 灯蓝牙连接管理（Windows 控制面板和 Mac 桥接共用）

- 不固定连哪一盏：持续扫描附近的 SIRUI 灯，自动挑一盏当"中转"
- 中转规则（实测）：连 C60X → 能控制全部；连 T60X → 只能控制 T60X
  所以优先连 C60X；它不在线就连信号最好的 T60X；C60X 回来了再切回去
- 发给当前够不着的灯的命令先留着（只留最新的），等够得着了再发
"""
import asyncio
import re
import time

from bleak import BleakClient, BleakScanner

FFF2 = "0000fff2-0000-1000-8000-00805f9b34fb"   # 控制命令
FFE2 = "0000ffe2-0000-1000-8000-00805f9b34fb"   # 握手
FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"   # 灯主动回报的消息（如 AT+SETADCV=095，疑似电量）
MFR_ID = 0x4C57                                  # 广播里的厂商 ID（ASCII "WL"）

# 可选：MAC → (目标ID, 系列, 型号)。正常情况下靠灯名（如 T60X-1A2B）就能认出灯，不需要填。
# 如果你的电脑读不到灯名，可以在这里手动加上自己灯的地址，例如：
#   "AA:BB:CC:DD:EE:FF": ("eeff", "T", "T60X"),
KNOWN = {}
FAMILY_OF = {tid: fam for tid, fam, model in KNOWN.values()}
NAME_RE = re.compile(r"^(([TC])\d+X)-([0-9A-F]{4})$")   # 例如 T60X-1A2B、C60X-3C4D
SEEN_TIMEOUT = 45                                         # 超过这么多秒没看到广播，就当它离线
SCAN_EVERY = 12                                           # 已连上时，每隔几秒扫描一次
SCAN_EVERY_IDLE = 1.5                                     # 还没连上时，扫得勤一点
SCAN_FOR = 4                                              # 每次最多扫几秒
EARLY_C = 0.8                                             # 没连上时：看到 C 系列，扫这么久就够了，马上去连
EARLY_ANY = 1.8                                           # 没连上时：只看到 T 系列，多等一会儿看 C 来不来


def classify(dev, adv):
    """认出这是不是 SIRUI 灯，返回 (目标ID, 系列, 型号) 或 None"""
    name = ((getattr(adv, "local_name", None) or dev.name or "")).upper()
    m = NAME_RE.match(name)
    if m:
        return m.group(3).lower(), m.group(2), m.group(1)
    if dev.address.upper() in KNOWN:
        return KNOWN[dev.address.upper()]
    if MFR_ID in (getattr(adv, "manufacturer_data", None) or {}) and re.match(r"^([0-9A-F]{2}:){5}[0-9A-F]{2}$", dev.address.upper()):
        tid = dev.address.replace(":", "")[-4:].lower()  # 不认识的新灯：目标ID = MAC 最后两字节
        return tid, FAMILY_OF.get(tid, "T"), "SIRUI"
    return None


def covers(hub_family, hub_tid, tid, tid_family):
    """连着 hub 时能不能控制 tid"""
    if tid == hub_tid:
        return True
    if hub_family == "C":
        return True
    return tid_family == "T"


class Link:
    """在 asyncio 里运行；send() 只能在同一个事件循环里调用（跨线程用 loop.call_soon_threadsafe）"""

    def __init__(self, on_status=None, on_log=None):
        self.on_status = on_status or (lambda s: None)
        self.on_log = on_log or (lambda m: None)
        self.seen = {}               # tid -> {"dev", "family", "t", "rssi"}
        self.client = None
        self.hub = None              # (tid, family)
        self.pending = {}            # key -> (tid, bytes)
        self.wake = asyncio.Event()
        self.kick = None             # 叫醒扫描循环（断线、取消暂停时用），在 run() 里创建
        self._last_status = None
        self._busy = False
        self._rescan_soon = False
        self._adcv = None
        self.paused = False          # True = 用户点了"断开"

    # ---------------------------------------------------------------- 对外
    def send(self, key, data):
        tid = data[1:3].hex()                                 # 帧里第 2、3 字节就是目标ID
        self.pending.pop(key, None)                           # 同类命令只留最新，并排到队尾
        self.pending[key] = (tid, data)
        self.wake.set()

    def online(self, tid):
        if not self.connected:
            return False
        htid, hfam = self.hub
        if tid == htid:
            return True
        s = self.seen.get(tid)
        recently = s is not None and time.monotonic() - s["t"] < SEEN_TIMEOUT
        return recently and covers(hfam, htid, tid, s["family"])

    async def set_paused(self, paused):
        """暂停：断开并且不再自动连接（让手机 app 或别的程序用）"""
        self.paused = paused
        if paused and self.client:
            c, self.client, self.hub = self.client, None, None
            try:
                await c.disconnect()
            except Exception:
                pass
        self._status()
        self.wake.set()
        if not paused and self.kick:
            self.kick.set()                                   # 取消暂停：立刻扫描重连

    @property
    def connected(self):
        return bool(self.client and self.client.is_connected and self.hub)

    async def run(self):
        self.kick = asyncio.Event()
        await asyncio.gather(self._scan_loop(), self._sender())

    # ---------------------------------------------------------------- 内部
    def _status(self):
        tids = sorted(self.seen)                              # 只报告真正扫描到过的灯
        st = {"hub": self.hub[0] if self.connected else None, "paused": self.paused,
              "online": {t: self.online(t) for t in tids},
              "lights": {t: {"family": self.seen[t]["family"], "model": self.seen[t]["model"]} for t in tids}}
        if st != self._last_status:
            self._last_status = st
            self.on_status(st)

    def _on_adv(self, dev, adv):
        info = classify(dev, adv)
        if info:
            tid, fam, model = info
            self.seen[tid] = {"dev": dev, "family": fam, "model": model, "t": time.monotonic(),
                              "rssi": getattr(adv, "rssi", None) or -100}

    def _best(self):
        now = time.monotonic()
        alive = [(tid, s) for tid, s in self.seen.items() if now - s["t"] < SEEN_TIMEOUT]
        if not alive:
            return None
        alive.sort(key=lambda x: (x[1]["family"] != "C", -x[1]["rssi"]))   # C 优先，其次信号强
        return alive[0]

    async def _scan_loop(self):
        while True:
            if not self._busy:
                was_connected, start = self.connected, time.monotonic()
                try:
                    async with BleakScanner(detection_callback=self._on_adv):
                        await self._scan_window(start)
                except Exception as e:
                    self.on_log("扫描出错：%r" % e)
                await self._choose_hub()
                if not was_connected and self.connected:
                    self._rescan_soon = True                  # 刚连上：很快再扫一轮，把其他灯补全
            self._status()
            self.wake.set()
            if self._rescan_soon:
                self._rescan_soon, wait = False, 2
            else:
                wait = SCAN_EVERY if (self.connected or self.paused) else SCAN_EVERY_IDLE
            self.kick.clear()
            try:
                await asyncio.wait_for(self.kick.wait(), wait)   # 断线时会被提前叫醒
            except asyncio.TimeoutError:
                pass

    async def _scan_window(self, start):
        """扫描最多 SCAN_FOR 秒；还没连上时，一看到合适的灯就提前结束"""
        while True:
            await asyncio.sleep(0.1)
            t = time.monotonic() - start
            if t >= SCAN_FOR:
                return
            if self.connected or self.paused:
                continue                                      # 已连上：慢慢扫，把灯都看全
            fams = {s["family"] for s in self.seen.values() if s["t"] >= start}
            if ("C" in fams and t >= EARLY_C) or (fams and t >= EARLY_ANY):
                return

    async def _choose_hub(self):
        if self.paused:
            return
        best = self._best()
        if not best:
            if not self.connected and not getattr(self, "_told_none", False):
                self._told_none = True                        # 只提示一次，别每轮扫描都刷屏
                self.on_log("附近没扫描到 SIRUI 灯（手机上的 SIRUI app 要关掉）")
            return
        self._told_none = False
        tid, s = best
        if self.connected:
            htid, hfam = self.hub
            if hfam == "C" or s["family"] != "C":
                return                                        # 已经是最好的了
            self.on_log("发现 %s-%s，切换过去（经它能控制全部灯）" % (s["model"], tid.upper()))
        await self._connect(tid, s)

    async def _connect(self, tid, s):
        self._busy = True
        try:
            name = "%s-%s" % (s["model"], tid.upper())
            self.on_log("正在连接 %s …" % name)
            c = BleakClient(s["dev"], disconnected_callback=self._on_disconnect,
                            winrt={"use_cached_services": True})   # Windows：用缓存的服务表，省掉重新读取
            await c.connect()
            await c.write_gatt_char(FFF2, b"\xe1", response=False)                       # 初始化
            await c.write_gatt_char(FFE2, bytes.fromhex("fe1d001d3a"), response=False)    # 握手
            try:
                self._adcv = None
                await c.start_notify(FFE1, lambda _, d, name=name: self._on_report(name, d))   # 订阅回报；失败也不影响控制
            except Exception as e:
                self.on_log("订阅灯的回报失败（不影响控制）：%r" % e)
            old, self.client, self.hub = self.client, c, (tid, s["family"])
            if old and old is not c:
                try:
                    await old.disconnect()                    # 新的连上了再断旧的
                except Exception:
                    pass
            self.on_log("已连接 %s" % name)
        except Exception as e:
            self.on_log("连接失败：%r" % e)
            self.seen.pop(tid, None)                          # 等下次扫描再看到它
        finally:
            self._busy = False
            self._status()
            self.wake.set()

    def _on_report(self, name, data):
        """灯回报的 AT+SETADCV=xxx：含义还没确认（疑似电量百分比），先只记到日志里，数值变了才记"""
        m = re.search(rb"AT\+SETADCV=(\d{3})", bytes(data))
        if m and m.group(1) != self._adcv:
            self._adcv = m.group(1)
            self.on_log("%s 回报 ADCV=%d（疑似电量）" % (name, int(self._adcv)))

    def _on_disconnect(self, c):
        if c is self.client:
            self.on_log("连接断开")
            self.client, self.hub = None, None
            self._status()
            if self.kick:
                self.kick.set()                               # 立刻重新扫描、重连

    async def _sender(self):
        while True:
            await self.wake.wait()
            self.wake.clear()
            for key in list(self.pending):
                if not self.connected:
                    break
                tid, data = self.pending[key]
                if not self.online(tid):
                    continue                                  # 够不着的先留着
                del self.pending[key]
                try:
                    await self.client.write_gatt_char(FFF2, data, response=False)
                    self.on_log("→ %s %s" % (tid, data[13:].hex()))
                except Exception as e:
                    self.pending.setdefault(key, (tid, data))
                    self.on_log("发送失败：%r" % e)
                    break
                await asyncio.sleep(0.06)
