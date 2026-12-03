"""Blender 场景公共定义：路径、时间轴数据、颜色、锚点坐标。

坐标：单位 = 小方边长；x 向右，y 向屏幕里（远离镜头），z 向上。镜头在 -y 一侧。
mascot.json 只给锚点名，锚点在三维里的位置全部在这里定。
"""
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
UI_DIR = BUILD / "frames" / "ui"
OUT_DIR = BUILD / "frames" / "3d"
TL = json.loads((BUILD / "timeline.json").read_text("utf-8"))
MS = json.loads((BUILD / "mascot.json").read_text("utf-8"))
FPS = TL["meta"]["fps"]
NFRAMES = TL["meta"]["frames"]
ROW = MS["meta"]["row"]
SEGS = MS["segments"]
SHOTS = TL["shots"]


def lin(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c) + (1.0,)


COL = dict(white=lin("#FFFFFF"), black=lin("#0A0A0A"), blue=lin("#1A3CFF"),
           light=lin("#EDEDED"), mid=lin("#8A8A8A"), orange=lin("#D97757"),
           desk=lin("#262626"), floor=lin("#F0F0F0"))

# 场景切换时刻：1-5 镜头推到屏幕上、小方跳进屏幕（15.0s 落进工作室），6-1 回到书桌
T_PASS = 15.0
T_DESK_BACK = 135.0


# 工作室里窗口是 16×10，小方放大 3 倍才和窗口成比例
SPACE_K = {"desk": 1.0, "screen": 1.0, "studio": 3.0}


def scene_of(t):
    """返回当前时刻所在的空间：desk / studio / page / concept。"""
    f = int(t * 30 + 1e-6)
    if 0 <= f < len(MS["frames"]):
        seg_i = MS["frames"][f][ROW.index("seg")]
        sp = SEGS[seg_i]["space"]
        if sp in ("page", "concept"):
            return sp
    return "studio" if T_PASS <= t < T_DESK_BACK else "desk"


# ───────────────────────── 书桌 ─────────────────────────
PX = 1 / 80                       # 界面 1 像素 = 1/80 单位，1280×800 界面 = 16×10
SCREEN_C = (0.0, 0.0, 9.5)        # 屏幕中心，朝 -y


def desk_px(px, py, y=-0.6):
    return ((px - 640) * PX, y, 14.5 - py * PX)


DESK = {
    "desk:entry": (2.8, 2.5, 0.0), "keyboard": (0.0, -6.8, 0.55), "key_start": (-3.0, -6.8, 0.55),
    "screen": (0.0, -0.9, 5.0), "monitor_stand": (0.0, -2.3, 0.25), "behind_screen": (2.8, 2.5, 0.0),
    "lamp": (9.5, -2.0, 0.0),
}
SCREEN = {"behind_bubble": desk_px(800, 190), "bubble": desk_px(560, 190)}
DESK_GAZE = {"claude.reply": desk_px(640, 330), "lamp": (9.5, -2.0, 7.5)}

# ───────────────────────── 工作室 ─────────────────────────
SY = 22.0                         # 展板所在的 y，工作室整体放在屏幕后方
BOARD_Z0 = 0.2
WIN_X = {"claude": -35.2, "chatgpt": -17.6, "photoshop": 0.0, "jimeng": 17.6, "jianying": 35.2, "wps": 52.8}
WIN_PX = {"wps": (1920, 1080, 1 / 109.0)}     # (界面宽, 高, 单位/像素)


def board_px(app, px, py):
    w, h, k = WIN_PX.get(app, (1280, 800, PX))
    return (WIN_X[app] + (px - w / 2) * k, SY - 0.05, BOARD_Z0 + (h - py) * k)


FY = SY - 1.6                     # 小方在展板前站立的 y
STUDIO = {
    "studio:entry": (-47.0, SY - 7.0, 0.0), "claude": (-33.2, FY, 0.0), "chatgpt": (-19.0, FY, 0.0),
    "photoshop": (1.5, FY, 0.0), "walk_through_end": (31.0, SY - 10.5, 0.0), "playhead_end": (41.5, FY, 0.0),
}
JIMENG_STAND = (13.6, SY - 0.8, 0.0)
JIANYING_LEFT = (28.5, FY, 0.0)
# 时间轴里 photoshop 锚点在 2-4 镜头起（seg 25–29）实际是站在即梦窗口前；walk_through_end 在 2-5 起是剪映窗口左端。
# 两处都在镜头硬切点上，所以只在这里改站位，不动 timeline。
STUDIO_OVERRIDE = {("photoshop", i): JIMENG_STAND for i in range(25, 30)}
STUDIO_OVERRIDE.update({("walk_through_end", i): JIANYING_LEFT for i in range(31, 40)})
STUDIO_GAZE = {
    "claude.notify": board_px("claude", 1060, 80), "chatgpt.input": board_px("chatgpt", 760, 704),
    "chatgpt.reply": board_px("chatgpt", 640, 300), "photoshop.canvas": board_px("photoshop", 500, 432),
    "jimeng.ref_slot": board_px("jimeng", 340, 700), "jimeng.progress": board_px("jimeng", 640, 400),
    "flying_image": (8.0, SY - 3.0, 5.0),
    "claude": board_px("claude", 800, 300), "chatgpt": board_px("chatgpt", 760, 500),
    "photoshop": board_px("photoshop", 500, 432),
}


# ───────────────────────── PPT 页面空间（WPS 窗口内坐标 → 世界坐标）─────────────────────────
# 页面空间：1920×1080 的 WPS 全屏，小方站在页面上，从 WPS 窗口的视角看。
# 世界坐标和工作室共用，但在 WPS 展板前面（wps 窗口在 x=52.8, y=SY）。
# 1920 像素 → 17.6 单位（和 wps 展板同宽），高度 1/109 k 下 1080px = 9.9 单位。
_PW = WIN_PX["wps"]   # (1920, 1080, 1/109)
def _pp(px, py, z_off=0.0):
    """WPS 页面像素坐标 → 世界坐标。py=1080 是页面底部（z=BOARD_Z0）。"""
    x = WIN_X["wps"] + (px - 960) * _PW[2]
    z = BOARD_Z0 + (1080 - py) * _PW[2] + z_off
    return (x, SY - 0.05, z)

# 12 列网格 margin 96，列宽 (1920-192)/12 = 144
_COL1_X = 96 + 72       # 第 1–2 栏中心 x（像素）
_COL12_X = 1920 - 96 - 72  # 第 11–12 栏中心 x
PAGE = {
    "corner_bl":  _pp(96,   970),
    "corner_br":  _pp(1824, 970),
    "gap":        _pp(960,  540),   # 页缝入口，居中
    "landing":    _pp(960,  900),   # 落在页面下方
    "bench":      _pp(760,  820),   # 纪录片长椅
    "esc_key":    _pp(960,  420),   # Esc 键帽
    "start_line": _pp(240,  880),   # 赛车起跑线
    "zone:col1-2":  _pp(_COL1_X,  820),
    "zone:col11-12":_pp(_COL12_X, 820),
    "zone:below": _pp(960, 1072),
}
CONCEPT = {
    "concept:entry": _pp(1600, 820),
    "white_band":    _pp(960,  540),
    "dashed_frames": _pp(960,  300),
    "panel_4":       _pp(1500, 400),
    "digital_human": _pp(1300, 300),
    "mockup":        _pp(960,  300),
    "center":        _pp(960,  540),
    "zone:col1-2":   _pp(_COL1_X,  820),
}

# page/concept 空间的镜头：摄像机正对 WPS 展板，从正面看
# 水平视场 = 36/35：距离 d 时画面宽 d*36/35。页面宽 1920/109，所以 d = 页宽*35/36，页面刚好铺满画面
_PAGE_W = _PW[0] * _PW[2]
_PAGE_D = _PAGE_W * 35 / 36
_PAGE_ZC = BOARD_Z0 + 540 * _PW[2]
PAGE_CAM = [(WIN_X["wps"], SY - _PAGE_D, _PAGE_ZC), (WIN_X["wps"], SY, _PAGE_ZC), 35]


def anchor_pos(space, name, seg_i):
    """锚点 → 世界坐标。"""
    if space == "desk":
        return DESK.get(name)
    if space == "screen":
        return SCREEN.get(name)
    if space == "studio":
        return STUDIO_OVERRIDE.get((name, seg_i)) or STUDIO.get(name)
    if space == "page":
        return PAGE.get(name)
    if space == "concept":
        return CONCEPT.get(name)
    return None


def anchor_gaze(space, name):
    if space == "desk":
        return DESK_GAZE.get(name) or DESK.get(name)
    if space == "studio":
        return STUDIO_GAZE.get(name) or STUDIO.get(name)
    if space == "page":
        return PAGE.get(name)
    if space == "concept":
        return CONCEPT.get(name)
    return SCREEN.get(name)


def lerp3(a, b, u):
    return tuple(a[i] + (b[i] - a[i]) * u for i in range(3))


def angle_lerp(a, b, u):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * u
