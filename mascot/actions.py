"""
小方动作库。

每个动作是一个函数 f(c: Ctx)，只往 c 里写“关键帧意图”，不做全局决策：
  - c.key(t, ease, **通道)     写关键帧；ease 决定这一帧到下一帧的插值
  - c.hit(default)             取接触时刻（args.hit 优先），登记为接触帧
  - c.go(to)                   沿锚点位移（u: 0→1），Blender 按锚点名解析位置
  - c.face / c.loc / c.calm …  朝向、瞬移、呼吸等标志

连续性、松弛回中性、拿物品的继承、眨眼与呼吸叠加、规则检查都在 solver.py。

坐标：单位 = 小方边长；x 右、y 前、z 上，相对当前锚点。角度为度。
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from timeline import BEAT, FPS  # noqa: E402

# ───────────────────────── 通道 ─────────────────────────
# 连续通道：插值。u = 锚点位移进度，fw = 朝向混合（face_from → face_to）。
CONT = ("u", "fw", "x", "y", "z", "yaw", "pitch", "roll", "s", "sq",
        "arm_l", "arm_r", "leg_l", "leg_r", "eye", "eye_dx", "eye_dy")
# 离散通道：阶跃。
DISC = ("vis", "pose", "eye_shape", "hold")
ANGLES = ("yaw", "pitch", "roll")

NEUTRAL = dict(u=1.0, fw=1.0, x=0.0, y=0.0, z=0.0, yaw=0.0, pitch=0.0, roll=0.0,
               s=1.0, sq=1.0, arm_l=12.0, arm_r=12.0, leg_l=0.0, leg_r=0.0,
               eye=1.0, eye_dx=0.0, eye_dy=0.0,
               vis=1, pose="stand", eye_shape="square", hold=None)

# 作品播放期间只允许这些动作
PLAYBACK_OK = {"sit", "idle", "nod", "blink", "sway", "hidden"}
# 这些动作不写 hold 时，继续拿着上一个动作的物品
CARRY = {"walk", "run", "carry_walk", "walk_through", "turn", "jump", "land"}

B = BEAT
H8 = BEAT / 2     # 八分音符
H16 = BEAT / 4    # 十六分音符


# ───────────────────────── 缓动 ─────────────────────────
def ease(name: str, x: float) -> float:
    if name == "const":
        return 0.0
    if name == "lin":
        return x
    if name == "in":
        return x * x
    if name == "out":
        return 1 - (1 - x) ** 2
    if name == "inout":
        return x * x * (3 - 2 * x)
    if name == "sine":
        return -(math.cos(math.pi * x) - 1) / 2
    if name == "back":          # 冲过头再回来
        c1 = 1.70158
        return 1 + (c1 + 1) * (x - 1) ** 3 + c1 * (x - 1) ** 2
    raise ValueError(f"未知缓动 {name}")


EASES = ("const", "lin", "in", "out", "inout", "sine", "back")


# ───────────────────────── 上下文 ─────────────────────────
class Ctx:
    def __init__(self, req: dict, state: dict, dialogue: dict):
        self.req = req
        self.action = req["action"]
        self.t0, self.t1 = req["t0"], req["t1"]
        self.args = dict(req.get("args") or {})
        self.state = state
        self.dialogue = dialogue
        self.keys: dict[str, list[list]] = {}
        self.events: list[dict] = []
        self.contacts: list[float] = []
        self.travel: str | None = None     # 目标锚点
        self.loc: str | None = None        # 瞬移到的锚点
        self.face: str | None = None       # 朝向目标
        self.face_dur: float | None = None
        self.base_s: float | None = None   # 改变本空间内的基础缩放
        self.calm = 0.0                    # 呼吸幅度（按拍下沉）
        self.calm_period = BEAT
        self.blinks = False                # 允许自动眨眼
        self.cut = False                   # 本段起点不要求连续

    @property
    def dur(self) -> float:
        return self.t1 - self.t0

    def at(self, frac: float, div: int = 8) -> float:
        """段内比例 → 秒，吸附到 1/div 拍网格，并夹在段内。"""
        q = BEAT / div
        t = round((self.t0 + frac * self.dur) / q) * q
        return min(max(t, self.t0), self.t1)

    def key(self, t: float, ease: str = "inout", **ch) -> None:
        assert ease in EASES, ease
        for k, v in ch.items():
            if k not in CONT and k not in DISC:
                raise KeyError(f"{self.action}: 未知通道 {k}")
            self.keys.setdefault(k, []).append([t, v, "const" if k in DISC else ease])

    def hit(self, default: float | None = None) -> float:
        h = self.args.get("hit", self.t1 if default is None else default)
        self.contacts.append(h)
        return h

    def hits(self) -> list[float]:
        hs = list(self.args.get("hits", []))
        self.contacts.extend(hs)
        return hs

    def event(self, t: float, kind: str, **kw) -> None:
        self.events.append({"t": t, "kind": kind, **kw})

    def go(self, to: str, t_start: float | None = None, t_end: float | None = None,
           ease: str = "lin") -> None:
        self.travel = to
        self.key(self.t0 if t_start is None else t_start, ease, u=0.0)
        self.key(self.t1 if t_end is None else t_end, "const", u=1.0)

    def calm_on(self, amp: float = 0.03, period: float = BEAT) -> None:
        self.calm, self.calm_period, self.blinks = amp, period, True


# ───────────────────────── 共用片段 ─────────────────────────
def _steps(c: Ctx, step: float, apex: float, leg: float, arm: float, lean: float,
           n: int | None = None) -> None:
    """原地或沿 u 的踏步：每步落地 z=0、腿交替、手反向摆。"""
    if n is None:
        n = max(1, round(c.dur / step))
    times = [c.t0 + i * c.dur / n for i in range(n + 1)]
    c.key(c.t0, pitch=lean)
    for i in range(n):
        a, b = times[i], times[i + 1]
        side = 1 if i % 2 == 0 else -1
        c.key(a, "out", z=0.0, sq=0.94)
        c.key((a + b) / 2, "in", z=apex, sq=1.04, leg_l=leg * side, leg_r=-leg * side,
              arm_l=12 - arm * side, arm_r=12 + arm * side)
        c.event(a, "step")
    c.key(c.t1, z=0.0, sq=1.0, leg_l=0.0, leg_r=0.0, pitch=0.0)


def _blink(c: Ctx, tb: float) -> None:
    c.key(tb - 2 / FPS, "lin", eye=1.0)
    c.key(tb, "lin", eye=0.0)
    c.key(tb + 3 / FPS, "inout", eye=1.0)


def _hop(c: Ctx, times: list[float], apex: float, squash: float = 0.82) -> None:
    """在 times 每个时刻落地（接触），两次落地之间起跳。"""
    times = sorted(t for t in times if c.t0 <= t <= c.t1)
    for i, t in enumerate(times):
        nxt = times[i + 1] if i + 1 < len(times) else c.t1
        c.key(t, "out", z=0.0, sq=squash)
        if nxt - t > 2 / FPS:
            c.key(t + (nxt - t) * 0.5, "in", z=apex, sq=1.06)
        c.contacts.append(t)
    if times:
        c.key(c.t1, z=0.0, sq=1.0)


# ───────────────────────── 静态与表情 ─────────────────────────
def a_hidden(c: Ctx) -> None:
    c.key(c.t0, vis=0)
    c.cut = True


def a_idle(c: Ctx) -> None:
    where = c.args.get("at") or c.args.get("inside")
    if where:
        c.loc = where
    if c.req["zone"] in ("col1-2", "col11-12", "below"):
        c.loc = f"zone:{c.req['zone']}"
    c.calm_on(0.03)


def a_sit(c: Ctx) -> None:
    pose = c.args.get("pose", "sit")
    if c.req["zone"] in ("col1-2", "col11-12", "below"):
        c.loc = f"zone:{c.req['zone']}"
    elif c.args.get("on"):
        c.loc = c.args["on"]
    if c.args.get("facing"):
        c.face = c.args["facing"]
    c.key(c.t0, pose=pose)
    settle = c.at(0) + min(H8, c.dur)
    if c.state["pose"] not in ("sit", "hug_knees"):
        c.key(c.t0, "out", z=c.state["z"], sq=0.9)
        c.key(settle, z=-0.25, sq=1.0)
    else:
        c.key(c.t0, z=-0.25)
    if pose == "hug_knees":
        c.key(settle, arm_l=60.0, arm_r=60.0, pitch=8.0)
    c.calm_on(0.015, 2 * BEAT)     # 播放期间更安静


def a_blink(c: Ctx) -> None:
    n = int(c.args.get("count", 1))
    for i in range(n):
        _blink(c, c.at((i + 0.5) / n, 16))
    c.calm_on(0.02)
    c.blinks = False


def a_nod(c: Ctx) -> None:
    down = c.at(0.4, 4)
    c.key(c.t0, "in", pitch=0.0, sq=1.0)
    c.key(down, "out", pitch=18.0, sq=0.95)
    c.key(c.t1, pitch=0.0, sq=1.0)


def a_watch(c: Ctx) -> None:
    c.face = c.args.get("target")
    c.key(c.at(0.25), eye_dy=0.15)
    c.calm_on(0.025)


def a_look(c: Ctx) -> None:
    c.face = c.args.get("target")
    c.key(c.at(0.25), eye_dy=0.4)
    c.calm_on(0.02)


def a_look_up(c: Ctx) -> None:
    if c.args.get("corner"):
        c.loc = f"corner_{c.args['corner']}"
    if c.args.get("scale") == "small":
        c.base_s = 0.6
    c.face = "camera"
    c.key(c.t0, pitch=-12.0, eye_dy=0.8)
    c.calm_on(0.02)


def a_read(c: Ctx) -> None:
    c.face = c.args.get("target")
    c.key(c.t0, pitch=6.0, eye_dy=-0.3)
    t = c.t0
    while t < c.t1 - 1e-9:                      # 每拍扫一行
        end = min(t + B * 0.8, c.t1)
        c.key(t, "lin", eye_dx=-0.6)
        c.key(end, "out", eye_dx=0.6)
        t += B
    c.key(c.t1, eye_dx=0.0, pitch=0.0)
    c.calm_on(0.02)
    c.blinks = False


def a_freeze(c: Ctx) -> None:
    for ch in ("x", "y", "z", "yaw", "pitch", "roll", "sq", "arm_l", "arm_r",
               "leg_l", "leg_r", "eye", "eye_dx", "eye_dy"):
        c.key(c.t0, "const", **{ch: c.state[ch]})
    if "eyes" in c.args:
        h = c.hit(c.t0)
        c.key(h, eye_shape=c.args["eyes"])
        c.key(h, "out", sq=1.12)
        c.key(min(h + H16, c.t1), sq=1.0)
    else:
        c.key(c.t0, eye_shape=c.state["eye_shape"])


def a_sway(c: Ctx) -> None:
    c.key(c.t0, eye_shape="line")
    c.key(c.at(0.25), "sine", roll=-6.0, x=-0.1)
    c.key(c.at(0.5), "sine", roll=4.0)
    c.key(c.at(0.75), "sine", roll=-2.0)
    c.key(c.t1, "out", roll=0.0, x=0.0)


def a_pose(c: Ctx) -> None:
    h = c.hit()
    c.key(c.at(0.4), "in", sq=0.85, z=0.0, arm_l=30.0, arm_r=30.0)
    c.key(h, "back", sq=1.1, z=0.2, arm_r=170.0, arm_l=40.0, roll=12.0)
    c.key(h, eye_shape="happy")


# ───────────────────────── 移动 ─────────────────────────
def a_walk(c: Ctx) -> None:
    to = c.args.get("to")
    if to:
        c.go(to)
        c.face = to
    _steps(c, H8, 0.18, 25.0, 20.0, 4.0)


def a_run(c: Ctx) -> None:
    to = c.args.get("to")
    if to:
        c.go(to)
        c.face = to
    _steps(c, H8, 0.45, 35.0, 35.0, 12.0, n=c.args.get("steps"))


def a_carry_walk(c: Ctx) -> None:
    c.key(c.t0, hold=c.args.get("item"))
    to = c.args.get("to")
    if to:
        c.go(to)
        c.face = to
    _steps(c, H8, 0.12, 20.0, 0.0, 2.0)
    c.key(c.t0, arm_l=85.0, arm_r=85.0)
    c.key(c.t1, arm_l=85.0, arm_r=85.0)


def a_walk_through(c: Ctx) -> None:
    c.go("walk_through_end")
    c.event(c.t0, "parallax", layers=c.args.get("layers"), amount=c.args.get("parallax"))
    _steps(c, H8, 0.15, 22.0, 18.0, 3.0)


def a_peek(c: Ctx) -> None:
    c.loc = c.args.get("frm", "peek")
    c.face = "camera"
    c.key(c.t0, "back", x=0.9, z=-0.6, roll=-10.0, eye_dx=-0.5)
    c.key(c.at(0.6), x=0.35, z=0.0, roll=0.0)
    c.key(c.t1, eye_dx=-0.2)


def a_jump(c: Ctx) -> None:
    dest = c.args.get("to") or c.args.get("into") or c.args.get("onto")
    if c.args.get("frm"):
        c.loc = c.args["frm"]
    height = 1.0 if "into" in c.args else 0.8 if "onto" in c.args else 1.4
    ta, tk = c.at(0.25), c.at(0.4)
    h = c.hit()
    tm = tk + (h - tk) / 2
    c.key(ta, "out", sq=0.78, pitch=10.0, arm_l=0.0, arm_r=0.0)
    c.key(tk, "out", sq=1.18, pitch=-5.0, z=0.0, arm_l=160.0, arm_r=160.0)
    c.key(tm, "in", sq=1.0, z=height, pitch=0.0, arm_l=120.0, arm_r=120.0)
    c.key(h, sq=0.75, z=0.0, arm_l=60.0, arm_r=60.0)
    if dest:
        c.go(dest, tk, h)
        c.face = dest


def a_land(c: Ctx) -> None:
    falling = c.state["vis"] == 0 or c.state["space"] != c.req["space"] or c.state["z"] > 0.05
    if falling:                                   # 从画外落进来
        h = c.hit(c.at(0.5, 4))
        c.key(c.t0, "in", z=3.0, sq=1.15, arm_l=150.0, arm_r=150.0)
        c.key(h, "out", z=0.0, sq=0.75, arm_l=60.0, arm_r=60.0)
    else:                                         # 接着跳跃的落地，只做恢复
        h = c.t0
    c.key(h + (c.t1 - h) * 0.4, "inout", sq=1.08, arm_l=40.0, arm_r=40.0)
    c.key(c.t1, sq=1.0, arm_l=12.0, arm_r=12.0)


def a_dive(c: Ctx) -> None:
    into = c.args.get("into", "screen")
    c.face = into
    tk = c.at(0.35)
    c.key(c.at(0.2), "out", sq=0.8, pitch=10.0)
    c.key(tk, "out", sq=1.3, pitch=50.0, arm_l=170.0, arm_r=170.0)
    c.key(c.at(0.65), "in", z=1.0)
    c.key(c.t1, z=0.6, s=(c.state["s"] or 1.0) * 0.15)
    c.go(into, tk, c.t1, "in")
    c.event(c.t1, "enter", into=into)


def a_fall(c: Ctx) -> None:
    land = c.args.get("land", c.t1)
    c.contacts.append(land)
    c.go("landing", c.t0, land, "in")
    c.key(c.t0, "lin", roll=0.0, arm_l=150.0, arm_r=150.0)
    c.key(land, roll=-360.0, sq=0.75, arm_l=60.0, arm_r=60.0)


def a_turn(c: Ctx) -> None:
    c.face = c.args.get("to", "camera")
    c.face_dur = c.dur
    c.key(c.at(0.5), "out", z=0.2)
    c.key(c.t1, z=0.0)


def a_sit_down(c: Ctx) -> None:
    on = c.args.get("on")
    h = c.hit()
    if on:
        c.go(on, c.t0, h, "inout")
    if c.args.get("facing"):
        c.face = c.args["facing"]
    c.key(c.t0 + (h - c.t0) / 2, "in", z=0.3)
    c.key(h, "out", z=-0.25, sq=0.85)
    c.key(h, pose="sit")
    c.key(c.t1, sq=1.0)


def a_crouch(c: Ctx) -> None:
    if c.args.get("at"):
        c.loc = c.args["at"]
    c.key(c.t0, pose="crouch")
    c.key(c.at(0.5), sq=0.8, z=-0.15, pitch=20.0, arm_l=30.0, arm_r=30.0)
    c.calm_on(0.015)


def a_hop(c: Ctx) -> None:
    hs = c.args.get("hits", [])
    times = ([c.t0] if hs and hs[0] > c.t0 + 1e-9 else []) + list(hs)
    _hop(c, times, 0.5)
    c.contacts = sorted(set(c.contacts))


def a_type_hop(c: Ctx) -> None:
    did = c.args.get("dialogue")
    mode = c.args.get("hops", "eighth")
    if mode == "chars":
        times = [t for t in c.dialogue[did]["char_times"] if c.t0 <= t < c.t1]
    else:
        n = round(c.dur / H8)
        times = [c.t0 + i * H8 for i in range(n)]
    _hop(c, times, 0.4)
    for i, t in enumerate(times):                 # 每跳换一个键位
        c.key(t, "out", x=round(0.5 * math.sin(i * 2.39996), 3))
        c.event(t, "key", dialogue=did)
    c.key(c.t1, x=0.0)


# ───────────────────────── 手上动作 ─────────────────────────
def a_wave(c: Ctx) -> None:
    c.face = c.args.get("toward")
    arm = "arm_l" if c.args.get("mirrored") else "arm_r"
    c.key(c.t0, "out", **{arm: c.state[arm]})
    c.key(c.at(0.2), **{arm: 150.0})
    t, k = c.at(0.2) + H8, 0
    while t < c.t1 - 1e-9:
        c.key(t, "sine", **{arm: 120.0 if k % 2 == 0 else 150.0}, roll=4.0 if k % 2 == 0 else -4.0)
        t, k = t + H8, k + 1
    c.key(c.t1, roll=0.0)
    c.key(c.t0, eye_shape="happy")


def a_push(c: Ctx) -> None:
    c.face = c.args.get("target")
    item = c.args.get("item")
    h = c.hit()
    if item:
        c.key(c.t0, hold=item)
    c.key(c.at(0.4), "in", pitch=-8.0, sq=1.06, arm_l=40.0, arm_r=40.0, y=-0.1)
    c.key(h, "out", pitch=14.0, sq=0.92, arm_l=95.0, arm_r=95.0, y=0.25)
    if h < c.t1 - 1e-9:
        c.key(c.t1, pitch=6.0, sq=1.0, y=0.15)
    if item:
        c.key(h, hold=None)
        c.event(h, "release", item=item)


def a_press(c: Ctx) -> None:
    h = c.hit()
    both = c.args.get("both_hands", True)
    up = 165.0
    ta = c.at(0.3)
    arms_up = dict(arm_l=up, arm_r=up) if both else dict(arm_r=up)
    arms_dn = dict(arm_l=60.0, arm_r=60.0) if both else dict(arm_r=60.0)
    c.key(ta, "in", z=0.5, sq=1.1, pitch=-5.0, **arms_up)
    c.key(h, "out", z=0.0, sq=0.78, pitch=10.0, **arms_dn)
    if h < c.t1 - 1e-9:
        c.key(min(h + H16, c.t1), sq=1.05)
        c.key(c.t1, sq=1.0, pitch=0.0)
    if c.args.get("key") in ("enter", "export"):
        c.key(h, eye_shape="happy")
    c.event(h, "press", key=c.args.get("key"))


def a_drag(c: Ctx) -> None:
    item = c.args.get("item")
    c.key(c.t0, hold=item)
    if c.args.get("lever"):
        c.go(f"{item}_end", c.t0, c.t1, "inout")
        c.key(c.at(0.25), pitch=10.0, arm_l=160.0, arm_r=160.0, leg_l=20.0)
        c.key(c.t1, pitch=0.0)
        return
    h = c.hit(c.at(0.75, 4))
    c.key(c.at(0.25), pitch=-15.0, arm_l=90.0, arm_r=90.0, leg_l=20.0)
    c.key(h, "out", pitch=-20.0, sq=0.9)
    c.key(c.t1, pitch=0.0, sq=1.0, leg_l=0.0)
    c.event(h, "snap", item=item)


def a_grab(c: Ctx) -> None:
    item = c.args.get("item")
    h = c.hit(c.at(0.6, 4))
    c.key(c.at(0.4), arm_l=95.0, arm_r=95.0, pitch=12.0, y=0.2)
    c.key(h, "out", sq=0.92)
    c.key(h, hold=item)
    c.key(c.t1, arm_l=80.0, arm_r=80.0, pitch=0.0, y=0.0, sq=1.0)


def a_catch(c: Ctx) -> None:
    item = c.args.get("item")
    h = c.hit(c.at(0.5, 4))
    if h > c.t0 + 1e-9:
        c.key(c.t0 + (h - c.t0) / 2, arm_l=130.0, arm_r=130.0, eye_dy=0.5)
    c.key(h, "out", sq=0.85, z=0.0, arm_l=100.0, arm_r=100.0, eye_dy=0.0)
    c.key(h, hold=item)
    c.key(c.t1, sq=1.0, arm_l=90.0, arm_r=90.0)


def a_toss(c: Ctx) -> None:
    into = c.args.get("into")
    c.face = into
    tr = c.at(0.6)
    c.key(c.t0, hold=c.state["hold"])
    c.key(c.at(0.3), "in", arm_l=-20.0, arm_r=-20.0, pitch=-8.0)
    c.key(tr, "out", arm_l=150.0, arm_r=150.0, pitch=12.0)
    c.key(tr, hold=None)
    c.key(c.t1, arm_l=60.0, arm_r=60.0, pitch=0.0)
    c.event(tr, "release", item=c.state["hold"], into=into)


def a_place(c: Ctx) -> None:
    item = c.args.get("item")
    h = c.hit(c.at(0.6, 4))
    c.key(c.t0, hold=item)
    c.key(c.at(0.5), sq=0.85, arm_l=50.0, arm_r=50.0, pitch=15.0)
    c.key(h, hold=None)
    c.key(c.t1, sq=1.0, pitch=0.0)
    c.event(h, "place", item=item, on=c.args.get("on"))


def a_lift(c: Ctx) -> None:
    c.key(c.t0, hold=c.args.get("item"), eye_shape="line")
    c.key(c.at(0.25), arm_l=170.0, arm_r=170.0, z=0.1)
    t, k = c.at(0.25) + H16, 0
    while t < c.t1 - 1e-9:                         # 吃力地抖
        c.key(t, "lin", sq=0.92 if k % 2 == 0 else 0.96)
        t, k = t + H16, k + 1


def a_tear(c: Ctx) -> None:
    c.key(c.t0, hold=c.args.get("item"))
    c.key(c.at(0.3), arm_l=90.0, arm_r=90.0)
    tt = c.at(0.6)
    c.key(tt, "out", arm_l=60.0, arm_r=130.0, sq=1.08)
    c.key(c.t1, sq=1.0)
    c.event(tt, "tear")


def a_fold(c: Ctx) -> None:
    hs = c.hits()
    c.key(c.t0, hold="paper", arm_l=90.0, arm_r=90.0)
    for i, h in enumerate(hs):
        nxt = hs[i + 1] if i + 1 < len(hs) else c.t1
        c.key(h, "out", sq=0.85, pitch=15.0, arm_l=60.0, arm_r=60.0)
        c.key(h + (nxt - h) / 2, sq=1.0, pitch=0.0, arm_l=90.0, arm_r=90.0)
        c.event(h, "fold", n=i + 1)
    if hs:
        c.key(hs[-1], hold="boat")


def a_stopwatch(c: Ctx) -> None:
    h = c.hit()
    c.key(c.t0, hold="stopwatch", pose="crouch")
    c.key(c.at(0.3), arm_r=150.0)
    c.key(h, "out", arm_r=135.0, sq=0.95)
    c.key(c.t1, sq=1.0)
    c.event(h, "click")


def a_rip(c: Ctx) -> None:
    h = c.hit()
    c.key(c.t0, hold=c.args.get("item"))
    c.key(h, "out", arm_r=160.0, pitch=-12.0, sq=1.08)
    c.key(c.t1, sq=1.0, pitch=0.0)
    c.event(h, "rip")


def a_open(c: Ctx) -> None:
    h = c.hit()
    c.key(c.at(0.4), "in", arm_l=40.0, arm_r=40.0, pitch=15.0, sq=0.88)
    c.key(h, "back", arm_l=170.0, arm_r=170.0, pitch=0.0, sq=1.12, z=0.3)
    c.key(h, eye_shape="happy")
    c.event(h, "open", item=c.args.get("item"))


def a_slate(c: Ctx) -> None:
    h = c.hit()
    c.key(c.t0, hold="clapper")
    c.key(c.at(0.3), arm_l=110.0, arm_r=110.0)
    c.key(h, "out", arm_l=70.0, arm_r=70.0, sq=0.9)
    c.event(h, "slate")


def a_flip(c: Ctx) -> None:
    hs = c.hits()
    c.face = "mockup"
    c.key(c.t0, arm_r=40.0)
    for i, h in enumerate(hs):
        nxt = hs[i + 1] if i + 1 < len(hs) else c.t1
        c.key(h, "out", arm_r=150.0)
        c.key(h + (nxt - h) / 2, arm_r=40.0)
        c.event(h, "flip", n=i + 1)


ACTIONS = {
    "hidden": a_hidden, "idle": a_idle, "sit": a_sit, "blink": a_blink, "nod": a_nod,
    "watch": a_watch, "look": a_look, "look_up": a_look_up, "read": a_read,
    "freeze": a_freeze, "sway": a_sway, "pose": a_pose,
    "walk": a_walk, "run": a_run, "carry_walk": a_carry_walk, "walk_through": a_walk_through,
    "peek": a_peek, "jump": a_jump, "land": a_land, "dive": a_dive, "fall": a_fall,
    "turn": a_turn, "sit_down": a_sit_down, "crouch": a_crouch, "hop": a_hop,
    "type_hop": a_type_hop,
    "wave": a_wave, "push": a_push, "press": a_press, "drag": a_drag, "grab": a_grab,
    "catch": a_catch, "toss": a_toss, "place": a_place, "lift": a_lift, "tear": a_tear,
    "fold": a_fold, "stopwatch": a_stopwatch, "rip": a_rip, "open": a_open,
    "slate": a_slate, "flip": a_flip,
}
