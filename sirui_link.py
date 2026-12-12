"""SIRUI 灯蓝牙连接管理（Windows 控制面板和 Mac 桥接共用）

- 持续扫描附近的 SIRUI 灯，扫到哪盏就直接连哪盏（电脑可以同时连好几盏）
  直连的好处：每盏灯都能回报自己的电量，命令也不用靠别的灯转发
- 某盏灯直连不上时，退回到"中转"：经已连上的灯转发命令
  中转规则（实测）：经 C60X → 能转发给全部；经 T60X → 只能转发给 T 系列
- 发给当前够不着的灯的命令先留着（只留最新的），等够得着了再发
"""
import asyncio
import re
import time

from bleak import BleakClient, BleakScanner

FFF2 = "0000fff2-0000-1000-8000-00805f9b34fb"   # 控制命令
FFE2 = "0000ffe2-0000-1000-8000-00805f9b34fb"   # 握手
FFE1 = "0000ffe1-0000-1000-8000-00805f9b34fb"   # 灯主动回报的消息（如 AT+SETADCV=095，疑似电量）
GAP_NAME = "00002a00-0000-1000-8000-00805f9b34fb"   # 标准的"设备名"特征
MFR_ID = 0x4C57                                  # 广播里的厂商 ID（ASCII "WL"）

# 可选：MAC → (目标ID, 系列, 型号)。正常情况下靠灯名（如 T60X-1A2B）就能认出灯，不需要填。
# 如果你的电脑读不到灯名，可以在这里手动加上自己灯的地址，例如：
#   "AA:BB:CC:DD:EE:FF": ("eeff", "T", "T60X"),
KNOWN = {}
FAMILY_OF = {tid: fam for tid, fam, model in KNOWN.values()}
NAME_RE = re.compile(r"^(([TC])\d+X)-([0-9A-F]{4})$")   # 例如 T60X-1A2B、C60X-3C4D
SEEN_TIMEOUT = 45                                         # 超过这么多秒没看到广播，就当它离线
SCAN_EVERY = 12                                           # 已连上时，每隔几秒扫描一次
SEARCH_HARD = 60                                          # 启动、连上、断开后的这么多秒内一直扫描
SCAN_FOR = 4                                              # 每次最多扫几秒
UNNAMED_GRACE = 0.6                                       # 广播里暂时没带灯名的，稍等一下（有的电脑永远读不到，那就连上后再问灯）


def classify(dev, adv):
    """认出这是不是 SIRUI 灯，返回 (目标ID, 系列, 型号) 或 None。型号是 "SIRUI" 表示没读到灯名"""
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
        self.seen = {}               # tid -> {"dev", "family", "model", "named", "heard", "t", "rssi"}
        self.clients = {}            # tid -> 已连上的 BleakClient
        self.battery = {}            # tid -> 电量百分比（灯自己回报的）
        self.pending = {}            # key -> (tid, bytes)
        self.wake = asyncio.Event()  # 叫醒发送循环
        self.kick = None             # 叫醒扫描循环（断线、取消暂停时用），在 run() 里创建
        self._last_status = None
        self._raw = {}               # tid -> 上一次的原始回报
        self._last_event = time.monotonic()   # 上次启动 / 连上 / 断开 / 恢复连接的时间
        self._heard_report = {}      # tid -> 上次收到回报（或上次催它回报）的时间
        self.fails = {}              # tid -> 连续连接失败的次数
        self._told_none = False
        self.paused = False          # True = 用户点了"断开"

    # ---------------------------------------------------------------- 对外
    def send(self, key, data):
        tid = data[1:3].hex()                                 # 帧里第 2、3 字节就是目标ID
        self.pending.pop(key, None)                           # 同类命令只留最新，并排到队尾
        self.pending[key] = (tid, data)
        self.wake.set()

    @property
    def hub(self):
        """当中转用的那盏：已连上的灯里，C 系列优先，其次信号强的。返回 (目标ID, 系列) 或 None"""
        live = [t for t, c in self.clients.items() if c.is_connected and t in self.seen]
        if not live:
            return None
        live.sort(key=lambda t: (self.seen[t]["family"] != "C", -self.seen[t]["rssi"], t))
        return live[0], self.seen[live[0]]["family"]

    @property
    def connected(self):
        return self.hub is not None

    def _route(self, tid):
        """发给 tid 的命令该写到哪个连接上：直连的优先，否则经中转灯；够不着返回 None"""
        c = self.clients.get(tid)
        if c and c.is_connected:
            return c
        hub, s = self.hub, self.seen.get(tid)
        if hub and s and time.monotonic() - s["t"] < SEEN_TIMEOUT and covers(hub[1], hub[0], tid, s["family"]):
            return self.clients[hub[0]]
        return None

    def online(self, tid):
        return self._route(tid) is not None

    async def set_paused(self, paused):
        """暂停：全部断开并且不再自动连接（让手机 app 或别的程序用）"""
        self.paused = paused
        self.on_log("手动断开" if paused else "恢复自动连接")
        self._last_event = time.monotonic()
        if paused:
            old, self.clients, self.battery = self.clients, {}, {}
            for c in old.values():
                try:
                    await c.disconnect()
                except Exception:
                    pass
        self._status()
        self.wake.set()
        if not paused and self.kick:
            self.kick.set()                                   # 取消暂停：立刻扫描重连

    async def run(self):
        self.kick = asyncio.Event()
        await asyncio.gather(self._scan_loop(), self._sender(), self._poller())

    # ---------------------------------------------------------------- 内部
    def _known(self, s, now):
        """这盏灯的型号确定了吗：读到了灯名，或者等了一会儿名字还是没来（那就按默认的 T 系列处理）"""
        return s["named"] or s["heard"] > UNNAMED_GRACE

    def _status(self):
        now = time.monotonic()
        # 只报告型号已经确定的灯：读到了名字，或者已经试着连过（连上后会问灯要名字）
        tids = sorted(t for t, s in self.seen.items() if s["named"] or s.get("tried"))
        hub = self.hub
        st = {"hub": hub[0] if hub else None, "paused": self.paused,
              "online": {t: self.online(t) for t in tids},
              "direct": {t: t in self.clients for t in tids},
              "battery": {t: self.battery[t] for t in tids if t in self.battery},
              "lights": {t: {"family": self.seen[t]["family"], "model": self.seen[t]["model"]} for t in tids}}
        if st != self._last_status:
            self._last_status = st
            self.on_status(st)

    def _on_adv(self, dev, adv):
        info = classify(dev, adv)
        if not info:
            return
        tid, fam, model = info
        now, old = time.monotonic(), self.seen.get(tid)
        named = model != "SIRUI"
        if old and old["named"] and not named:
            fam, model, named = old["family"], old["model"], True     # 这次广播没带名字：沿用之前读到的
        heard = old["heard"] + min(now - old["t"], 1.0) if old else 0.0   # 累计"听到它广播"的时间（不算没在扫描的空档）
        self.seen[tid] = {"dev": dev, "family": fam, "model": model, "named": named, "heard": heard, "t": now,
                          "tried": bool(old and old.get("tried")),
                          "rssi": getattr(adv, "rssi", None) or -100}
        if old is None or (old["model"], old["named"]) != (model, named) or now - old["t"] >= SEEN_TIMEOUT:
            self._status()                                    # 新出现 / 刚读到名字 / 离线后又回来：马上通知界面
            self.wake.set()

    def _targets(self, since=0.0):
        """扫描到了、型号确定了、但还没连上的灯；C 系列排前面，其次信号强的"""
        now = time.monotonic()
        ts = [(t, s) for t, s in self.seen.items()
              if t not in self.clients and s["t"] >= since and now - s["t"] < SEEN_TIMEOUT and self._known(s, now)]
        ts.sort(key=lambda x: (x[1]["family"] != "C", -x[1]["rssi"]))
        return ts

    async def _scan_loop(self):
        while True:
            if self.paused:
                await self._rest(SCAN_EVERY)
                continue
            target = None
            try:
                async with BleakScanner(detection_callback=self._on_adv):
                    target = await self._scan_until_target()
            except Exception as e:
                self.on_log("扫描出错：%r" % e)
                await asyncio.sleep(2)
            if target and not self.paused:
                await self._connect(*target)                  # 连接时先停掉扫描，连完马上接着扫
                continue
            self._status()
            self.wake.set()
            await self._rest(3 if self._missing() else SCAN_EVERY)

    def _missing(self):
        """有没有见过但现在没连上的灯"""
        return any(t not in self.clients for t in self.seen)

    async def _rest(self, seconds):
        self.kick.clear()
        try:
            await asyncio.wait_for(self.kick.wait(), seconds)    # 断线、取消暂停时会被提前叫醒
        except asyncio.TimeoutError:
            pass

    async def _scan_until_target(self):
        """一直扫，直到扫到一盏还没连的灯（返回它）。一盏都没连上时不停地扫；
        已经连上一些时：刚启动、刚有灯连上或断开的一分钟内也不停地扫（有的灯要过很久才被扫到），之后才扫扫停停"""
        start = time.monotonic()
        while True:
            await asyncio.sleep(0.1)
            if self.paused:
                return None
            now = time.monotonic()
            ts = self._targets(now - 3)                       # 最近 3 秒内还听到它广播的才去连
            if ts:
                return ts[0]
            if not self.clients:
                if now - start > 6 and not self._told_none:
                    self._told_none = True                    # 只提示一次
                    self.on_log("还没扫描到 SIRUI 灯（手机上的 SIRUI app 要关掉），继续找 …")
            elif now - start >= SCAN_FOR and now - self._last_event > SEARCH_HARD and not self._missing():
                return None                                   # 都连上了、也安静了一阵：歇一会儿再扫
            elif now - start >= 30 and now - self._last_event > SEARCH_HARD:
                return None                                   # 有灯一直连不上：也别扫个不停

    async def _poller(self):
        """有的灯（C60X）只在握手时回报一次电量：隔一阵没动静就再握一次手，请它再报一次"""
        while True:
            await asyncio.sleep(10)
            now = time.monotonic()
            for tid, c in list(self.clients.items()):
                if now - self._heard_report.get(tid, 0) > 30 and c.is_connected:
                    self._heard_report[tid] = now
                    try:
                        await c.write_gatt_char(FFE2, bytes.fromhex("fe1d001d3a"), response=False)
                    except Exception:
                        pass

    async def _connect(self, tid, s):
        """连上一盏灯，成功返回 1，失败返回 0"""
        name = "%s-%s" % (s["model"], tid.upper())
        c = None
        self.on_log("正在连接 %s …" % name)
        try:
            c = BleakClient(s["dev"], disconnected_callback=lambda c, tid=tid: self._on_disconnect(tid, c))
            await c.connect()
            await c.write_gatt_char(FFF2, b"\xe1", response=False)                       # 初始化
            await c.write_gatt_char(FFE2, bytes.fromhex("fe1d001d3a"), response=False)    # 握手
            if not s["named"]:                                # 广播里一直没读到灯名：连上后直接问灯要
                try:
                    raw = await asyncio.wait_for(c.read_gatt_char(GAP_NAME), 2)
                    m = NAME_RE.match(bytes(raw).decode("utf-8", "ignore").strip("\x00 ").upper())
                    if m and m.group(3).lower() == tid:
                        s["family"], s["model"], s["named"] = m.group(2), m.group(1), True
                        name = "%s-%s" % (s["model"], tid.upper())
                except Exception:
                    pass                                      # 问不到就按默认的 T 系列处理
            self.clients[tid] = c
            self._heard_report[tid] = self._last_event = time.monotonic()
            s["tried"] = True
            self.fails.pop(tid, None)
            self._told_none = False
            self.on_log("已连接 %s" % name)
        except Exception as e:
            self.on_log("连接 %s 失败：%r" % (name, e))
            s["t"] = 0                                        # 等下次扫描再看到它才重试
            self.fails[tid] = self.fails.get(tid, 0) + 1
            if self.fails[tid] >= 2:
                s["tried"] = True                             # 连着两次都连不上：先按默认型号显示出来（可以靠别的灯转发）
            try:
                if c:
                    await c.disconnect()                      # 别留着半截连接占住这盏灯
            except Exception:
                pass
            return 0
        finally:
            self._status()
            self.wake.set()
        try:
            await c.start_notify(FFE1, lambda _, d, tid=tid: self._on_report(tid, d))   # 订阅电量回报；失败也不影响控制
        except Exception as e:
            self.on_log("订阅 %s 的电量回报失败（不影响控制）：%r" % (name, e))
        return 1

    def _on_report(self, tid, data):
        """灯回报 AT+SETADCV=xxx：xxx 是按电池电压估的电量百分比（开大亮度时会被拉低）；实测插着充电线时固定是 095"""
        data = bytes(data)
        self._heard_report[tid] = time.monotonic()
        if data.startswith(b"AT+") and self._raw.get(tid) != data:                        # 原始回报变了就记一条，用来弄清数字后面那几个字节的含义
            self._raw[tid] = data
            self.on_log("%s 回报 %s" % (tid.upper(), "".join(chr(b) if 32 <= b < 127 else "." for b in data)))
        m = re.search(rb"AT\+SETADCV=(\d{3})", data)
        if m and tid in self.clients and self.battery.get(tid) != int(m.group(1)):
            self.battery[tid] = int(m.group(1))
            self._status()

    def _on_disconnect(self, tid, c):
        if self.clients.get(tid) is not c:
            if not self.paused:
                self.on_log("（%s 的一个旧连接关闭了）" % tid.upper())
        else:
            del self.clients[tid]
            self._last_event = time.monotonic()
            self.battery.pop(tid, None)
            if tid in self.seen:
                self.seen[tid]["t"] = 0                       # 要重新扫描到才算在线
                self.on_log("%s-%s 的连接断开" % (self.seen[tid]["model"], tid.upper()))
            self._status()
            if self.kick:
                self.kick.set()                               # 立刻重新扫描、重连

    async def _sender(self):
        while True:
            await self.wake.wait()
            self.wake.clear()
            for key in list(self.pending):
                tid, data = self.pending[key]
                c = self._route(tid)
                if c is None:
                    continue                                  # 够不着的先留着
                del self.pending[key]
                try:
                    await c.write_gatt_char(FFF2, data, response=False)
                    self.on_log("→ %s %s" % (tid, data[13:].hex()))
                except Exception as e:
                    self.pending.setdefault(key, (tid, data))
                    self.on_log("发送失败：%r" % e)
                    break
                await asyncio.sleep(0.06)
