#!/usr/bin/env python3
"""timeline.py · 全片唯一时间源

《跟着 AI 小助手，探索一个创意工作室》 依据 storyboard.md v0.2。

所有时间都用 bar(小节, 拍, 拍内分数) 书写，导出为秒和帧。其他模块只读
build/timeline.json，不自行写死时间。

用法:
    python timeline.py            校验并导出 build/timeline.json
    python timeline.py --check    只校验，不导出
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

# ───────────────────────── 基本参数 ─────────────────────────
BPM = 128
FPS = 30
BEAT = 60 / BPM            # 0.46875 s，二进制可精确表示，累加无误差
BAR = 4 * BEAT             # 1.875 s
BARS = 83
DURATION = BARS * BAR      # 155.625 s

ROOT = Path(__file__).resolve().parent      # production/
SRC_DIR = ROOT.parent                       # 源素材目录（只读）
BUILD = ROOT / "build"

# 12 栏网格。左右边距 96px 来自视觉规范；栏间距 24px 是本文件的假设。
GRID = {"width": 1920, "height": 1080, "margin": 96, "columns": 12, "gutter": 24}


def bar(n: int, beat: int = 1, frac: float = 0.0) -> float:
    """第 n 小节第 beat 拍（都从 1 开始）再加 frac 拍，返回秒。"""
    return ((n - 1) * 4 + (beat - 1) + frac) * BEAT


def beats(k: float) -> float:
    return k * BEAT


def frame(sec: float) -> int:
    """剪辑点取整：四舍五入到最近整帧（不用 Python 的银行家舍入）。"""
    return math.floor(sec * FPS + 0.5)


def on_grid(t: float, div: int = 1) -> bool:
    """t 是否落在 1/div 拍的网格上。"""
    x = t / (BEAT / div)
    return abs(x - round(x)) < 1e-9


def _col_x(c: int) -> float:
    g = GRID
    colw = (g["width"] - 2 * g["margin"] - (g["columns"] - 1) * g["gutter"]) / g["columns"]
    return g["margin"] + (c - 1) * (colw + g["gutter"]), colw


def _zone_rect(c0: int, c1: int) -> list[float]:
    x0, colw = _col_x(c0)
    x1 = _col_x(c1)[0] + colw
    return [round(x0, 1), round(x1, 1)]


# 作品播放时角色可待的区域。below 只在竖屏 9:16 画框下方可用（画框高 ≤ 82%）。
ZONES = {
    "col1-2": {"x": _zone_rect(1, 2), "max_area": 0.12},
    "col11-12": {"x": _zone_rect(11, 12), "max_area": 0.12},
    "below": {"y_min": round(GRID["height"] * 0.82), "max_area": 0.12, "layouts": ["9:16"]},
    "free": {},
    "off": {},
}
PLAYBACK_ACTIONS = {"sit", "idle", "nod", "blink", "sway", "hidden"}

# ───────────────────────── 源素材 ─────────────────────────
SOURCES = {
    "mv":   {"file": "音乐mv.mp4",   "w": 1280, "h": 720,  "dur": 55.233},
    "c4d":  {"file": "4cd动画.mp4",  "w": 1920, "h": 1080, "dur": 7.011},
    "docu": {"file": "纪录片.mp4",   "w": 544,  "h": 960,  "dur": 237.337},
    "tvc":  {"file": "tvc广告.mp4",  "w": 1276, "h": 720,  "dur": 32.485},
    "ecom": {"file": "带货视频.mp4", "w": 720,  "h": 1280, "dur": 22.175},
}
TVC_FORBIDDEN = [(4.0, 6.0), (30.0, math.inf)]   # 品牌尾翼与 30 s 之后

# ───────────────────────── 镜头 ─────────────────────────
# (镜号, 幕, 起始小节, 结束小节[不含], render, 机位, 内容)
SHOT_TABLE = [
    ("1-1", 1, 1, 3, "3d", "中景正对显示器，极慢推进", "暗处书桌，屏幕亮起，Claude 界面淡入"),
    ("1-2", 1, 3, 5, "3d", "推到屏幕占画面 70%", "用户消息逐字打出，第 4 小节末送达"),
    ("1-3", 1, 5, 7, "mix", "固定，屏幕满画面", "小方从气泡后探头，眨眼读完，点头，推开气泡"),
    ("1-4", 1, 7, 8, "3d", "拉回桌面中景，跟随跳跃弧线", "小方跳出屏幕落在键盘上，回头招手"),
    ("1-5", 1, 8, 9, "3d", "跟随前推，穿过屏幕平面，不切镜", "助跑两步跳回屏幕，像素放大成白色工作室"),
    ("2-1", 2, 9, 11, "3d", "广角全景，横移到 Claude 窗口", "五扇窗口一字排开，任务卡弹出，小方扛走"),
    ("2-2", 2, 11, 14, "3d", "中近景，窗口占 60%", "ChatGPT：塞卡、跳键打字、回车、回复变纸带"),
    ("2-3", 2, 14, 16, "3d", "俯拍 45°，画布占 60%", "Photoshop：拖蓝色矩形吸附网格，导出飞图"),
    ("2-4", 2, 16, 19, "3d", "推进窗口，展开时后拉，跟随穿层（视差 1:0.6）", "即梦：参考图、打字、展开成纸片层、折回缩略图"),
    ("2-5", 2, 19, 21, "3d", "侧面低机位跟拍", "剪映：放缩略图，拖播放头"),
    ("2-6", 2, 21, 22, "3d", "后拉到全景", "导出完成，Claude 通知，第六扇窗口 WPS 亮起，转身"),
    ("3-1", 3, 22, 24, "mix", "WPS 飞到中央充满画面", "封面 p01，蓝块横扫露出文字；Drop"),
    ("3-2", 3, 24, 26, "mix", "向右下角推近", "小方掀页角，露出 p03 目录"),
    ("3-3", 3, 26, 28, "mix", "跟随穿过缝隙，页面变地面", "目录编号掠过，01 放大成遮罩"),
    ("4-1", 4, 28, 29, "mix", "中景", "p04 MUSIC / VIDEO，撕纸三折成纸船"),
    ("4-2", 4, 29, 30, "mix", "跟随纸船横移", "纸船沿线漂进画框，匹配剪辑接 MV"),
    ("4-3", 4, 30, 34, "mix", "固定，画框占 70%", "p06 MV 三段，小方第 1 栏抱膝"),
    ("4-4", 4, 34, 35, "mix", "低机位仰拍键帽", "p07 3D / MOTION，方格地面，按下巨型 Esc"),
    ("4-5", 4, 35, 39, "mix", "固定，画框占 75%", "p09 C4D 完整播放 + 0.5 s 停留，小方第 12 栏"),
    ("4-6", 4, 39, 40, "mix", "从长椅高度上摇到竖屏画框", "p10 DOCU– / MENTARY，走到长椅坐下"),
    ("4-7", 4, 40, 45, "mix", "固定", "p12 纪录片四段，小方坐在画框下方"),
    ("4-8", 4, 45, 46, "mix", "贴地低机位", "p13 T / V / C，起跑线，秒表"),
    ("4-9", 4, 46, 50, "mix", "固定，画框占 75%", "p15 TVC 四段，小方第 12 栏，过车时晃一下"),
    ("4-10", 4, 50, 51, "mix", "中景", "p16 E– / COMMERCE，推箱撕胶带，样机滑入"),
    ("4-11", 4, 51, 55, "mix", "固定", "p18 带货四段，小方第 1 栏，末拍蓝块放大"),
    ("5-1", 5, 55, 57, "mix", "正面平移", "PART 2 · CONCEPT，白色横带，五个虚线画框落下"),
    ("5-2", 5, 57, 60, "mix", "打板后切胶片条，合拢成全屏", "p19–20 AI 真人剧情短剧"),
    ("5-3", 5, 60, 63, "mix", "俯拍 4 格，推进最后一格", "p21–22 AI 漫剧，跳格子"),
    ("5-4", 5, 63, 66, "mix", "三分屏", "p23–24 AI 数字人口播，镜像挥手"),
    ("5-5", 5, 66, 69, "mix", "快速推进", "p25–26 AI 游戏宣传，技能姿势"),
    ("5-6", 5, 69, 72, "mix", "倾斜样机", "p27–28 AI PPT，翻到封面愣住"),
    ("5-7", 5, 72, 73, "mix", "后拉", "五个缩略图聚拢成窗口，外框变显示器边框"),
    ("6-1", 6, 73, 76, "3d", "从屏幕里往外穿，拉回第一幕桌面机位", "跳出屏幕落键盘（镜像 1-4），台灯已亮"),
    ("6-2", 6, 76, 79, "3d", "键盘俯拍，再切显示器中近景", "跳键打字、回车、Claude 回复、朝镜头点头"),
    ("6-3", 6, 79, 82, "3d", "慢推显示器（同 1-2 机位）", "p29 结束页，小方坐在显示器底座"),
    ("6-4", 6, 82, 84, "3d", "固定", "挥手、走回屏幕后，屏幕休眠，台灯熄灭，黑场"),
]


def build_shots() -> list[dict]:
    out = []
    for sid, act, b0, b1, render, cam, desc in SHOT_TABLE:
        s, e = bar(b0), bar(b1)
        out.append({"id": sid, "act": act, "bars": [b0, b1 - 1], "start": s, "end": e,
                    "f0": frame(s), "f1": frame(e), "render": render, "cam": cam, "desc": desc})
    return out


# ───────────────────────── 对白与屏幕文字 ─────────────────────────
def type_times(t0: float, t1: float, text: str) -> list[float]:
    """把逐字出现的时间均匀铺在 [t0, t1) 上，再量化到 1/32 音符网格（1/16 放不下长句）。"""
    q = BEAT / 8
    n = len(text)
    times, last = [], -1
    for i in range(n):
        k = math.floor((t0 + i * (t1 - t0) / n) / q + 0.5)
        k = max(k, last + 1)
        times.append(k * q)
        last = k
    if times[-1] >= t1:
        raise ValueError(f"文字太长，{t0}–{t1} 放不下：{text}")
    return times


def build_dialogue() -> list[dict]:
    def d(did, t, t_end, speaker, where, mode, text, **kw):
        rec = {"id": did, "t": t, "t_end": t_end, "speaker": speaker, "where": where,
               "mode": mode, "text": text}
        if mode == "type":
            rec["char_times"] = type_times(t, t_end, text)
        rec.update(kw)
        return rec

    return [
        d("D1", bar(3, 2), bar(4, 3), "user", "claude", "type",
          "今天，带大家看看你的 AI 创作工作室吧。", sent=bar(4, 4)),
        d("D2", bar(9, 4), bar(10, 3), "claude", "claude.task_card", "pop", "第一步：整理作品集框架。"),
        d("D3", bar(11, 3), bar(12, 2), "mascot", "chatgpt.input", "type",
          "把 10 个作品排成一份作品集。", sent=bar(12, 2)),
        d("D4", bar(12, 3), bar(13, 3), "chatgpt", "chatgpt.reply", "stream",
          "真实项目 5 个 · 概念样例 5 个 · 共 35 页。"),
        d("D5", bar(16, 3), bar(17, 2), "mascot", "jimeng.input", "type", "按这张图，生成一个场景。"),
        d("D6", bar(21, 2), bar(22), "claude", "claude.notify", "pop", "素材齐了，打开作品集。"),
        d("D7", bar(22), bar(26), "-", "wps.p01", "mask_reveal", "AI CREATIVE PORTFOLIO — 2026",
          reveal=beats(1)),
        d("D7b", bar(22) + 0.15, bar(26), "-", "wps.p01", "mask_reveal",
          "AI 驱动创意，让想象落地成作品。\n黎富城", reveal=beats(1)),
        d("D8", bar(55), bar(57), "-", "page.part2", "reveal", "PART 2 · CONCEPT\n概念样例 · 为展示能力而创作"),
        d("D9", bar(76), bar(76, 4, 0.5), "mascot", "claude.input", "type", "作品集展示完成。", sent=bar(77)),
        d("D10", bar(77, 2), bar(78), "claude", "claude.reply", "stream", "任务完成。创意已经变成作品。"),
        d("D11", bar(79), bar(83, 4), "-", "wps.p29", "reveal",
          "黎富城 · AI 视频创作 + 剪辑 · 微信同号 18176794659"),
    ]


# ───────────────────────── 软件界面状态 ─────────────────────────
def build_ui() -> list[dict]:
    rows = {
        "claude": [
            ("boot", 0.0, bar(2)), ("idle", bar(2), bar(3, 2)),
            ("typing", bar(3, 2), bar(4, 4), {"dialogue": "D1"}),
            ("sent", bar(4, 4), bar(9)),
            ("panel", bar(9), bar(9, 4)),
            ("task_card", bar(9, 4), bar(10, 3), {"dialogue": "D2"}),
            ("panel_dim", bar(10, 3), bar(21, 2)),
            ("notify", bar(21, 2), bar(22), {"dialogue": "D6"}),
            ("desk_idle", bar(73), bar(76)),
            ("typing", bar(76), bar(77), {"dialogue": "D9"}),
            ("reply", bar(77), bar(79), {"dialogue": "D10"}),
        ],
        "chatgpt": [
            ("panel_idle", bar(9), bar(11)),
            ("active_input", bar(11), bar(11, 3)),
            ("typing", bar(11, 3), bar(12, 2), {"dialogue": "D3"}),
            ("sending", bar(12, 2), bar(12, 3)),
            ("reply", bar(12, 3), bar(13, 3), {"dialogue": "D4"}),
            ("reply_torn", bar(13, 3), bar(14)),
            ("panel_dim", bar(14), bar(22)),
        ],
        "photoshop": [
            ("panel_idle", bar(9), bar(14)),
            ("active", bar(14), bar(14, 2)),
            ("drag_layer", bar(14, 2), bar(15)),
            ("snapped", bar(15), bar(15, 3)),
            ("export", bar(15, 3), bar(16)),
            ("panel_dim", bar(16), bar(22)),
        ],
        "jimeng": [
            ("panel_idle", bar(9), bar(16)),
            ("ref_drop", bar(16), bar(16, 3)),
            ("typing", bar(16, 3), bar(17, 2), {"dialogue": "D5"}),
            ("generating", bar(17, 2), bar(18)),
            ("unfold", bar(18), bar(18, 4), {"layers": 4, "content": "p26_environment"}),
            ("fold", bar(18, 4), bar(19)),
            ("panel_dim", bar(19), bar(22)),
        ],
        "jianying": [
            ("panel_idle", bar(9), bar(19)),
            ("timeline_drop", bar(19), bar(19, 3)),
            ("scrub", bar(19, 3), bar(20, 4)),
            ("export_progress", bar(21), bar(21, 2)),
            ("done", bar(21, 2), bar(22)),
        ],
        "wps": [
            ("window_lit", bar(21, 2), bar(22)),
            ("slideshow", bar(22), bar(72), {"pages": "pages"}),
            ("end_page", bar(79), bar(83, 4), {"page": "p29"}),
        ],
        "monitor": [
            ("sleep", bar(83, 4), DURATION),
        ],
    }
    out = []
    for app, states in rows.items():
        for st in states:
            rec = {"app": app, "state": st[0], "start": st[1], "end": st[2]}
            if len(st) > 3:
                rec["args"] = st[3]
            out.append(rec)
    # 剪映 scrub 与 export 之间的一拍（bar20 b4）是按导出键的动作，界面停在 scrub 末帧。
    out.append({"app": "jianying", "state": "scrub_end", "start": bar(20, 4), "end": bar(21)})
    return sorted(out, key=lambda r: (r["app"], r["start"]))


# ───────────────────────── 作品片段 ─────────────────────────
PROJECTS = [
    {"key": "mv", "title": "音乐 MV《寂寞烟火》",
     "info": "音乐 MV《寂寞烟火》· 动画 MV · 55 秒 · 即梦 · Muse · GPT · 剪映",
     "layout": "16:9", "frame_pct": 70, "audio": "source_up",
     "at": bar(29, 4), "duotone_until": bar(30),
     # (入点, 时长, 分镜标注的出点, 说明)
     "segs": [(17.2, beats(8), 20.6, "灯塔光束"), (37.9, beats(5), 40.2, "漫天纸船"),
              (41.4, beats(4), 43.1, "烟火")]},
    {"key": "c4d", "title": "C4D 风格三维动画",
     "info": "C4D 风格三维动画 · 机械键盘轴体拆解 · 7 秒 · Claude 生成",
     "layout": "16:9", "frame_pct": 75, "audio": "source_main",
     "at": bar(35), "duotone_until": bar(35, 2),   # 原片 0.47 s 键帽弹起，取最近拍点
     # 源 7.011 s，末帧须 ≤ dur − 半帧；播 6.98 s + 定格补满 4 小节（7.5 s）
     "hold": 4 * BAR - 6.98,
     "segs": [(0.0, 6.98, 7.0, "完整播放")]},
    {"key": "docu", "title": "纪录片",
     "info": "纪录片 · 文博纪录短片 · 3 分 57 秒 · 即梦 · Muse · GPT · 剪映",
     "layout": "9:16", "frame_pct": 82, "audio": "music_bed_only_else_mute",
     "at": bar(40), "duotone_until": bar(40, 3),
     "segs": [(0.0, beats(5), 2.34, "一面墙"), (44.5, beats(5), 46.84, "1303"),
              (118.7, beats(5), 121.04, "佛·走了"), (207.7, beats(5), 210.04, "原作·还在纽约")]},
    {"key": "tvc", "title": "TVC 广告",
     "info": "TVC 广告 · 汽车广告 · 32 秒 · 即梦 · Muse · GPT · 剪映",
     "layout": "16:9", "frame_pct": 75, "audio": "source_up",
     "at": bar(46), "duotone_until": bar(46, 3),
     "segs": [(2.0, BAR, 3.9, "车灯亮起"), (10.2, BAR, 12.0, "驶出维修区"),
              (18.3, BAR, 20.1, "俯拍过弯"), (22.3, BAR, 24.2, "车轮压过路肩")]},
    {"key": "ecom", "title": "跨境电商带货短视频",
     "info": "跨境电商带货短视频 · 22 秒 · 即梦 · Muse · GPT · 剪映",
     "layout": "9:16", "frame_pct": 82, "audio": "source_up", "show_labels": True,
     "at": bar(51), "duotone_until": bar(51, 3),
     "segs": [(0.0, BAR, 1.9, "开头钩子"), (9.7, BAR, 11.6, "开箱"),
              (13.9, BAR, 15.8, "装盆"), (18.0, BAR, 19.9, "摆放效果")]},
]


def build_clips() -> list[dict]:
    out = []
    for p in PROJECTS:
        src = SOURCES[p["key"]]
        t = p["at"]
        for i, (tin, dur, sb_out, note) in enumerate(p["segs"]):
            last = i == len(p["segs"]) - 1
            hold = p.get("hold", 0.0) if last else 0.0
            rec = {
                "id": f"{p['key']}-{i + 1}", "project": p["key"], "src": src["file"],
                "in": round(tin, 6), "out": round(tin + dur, 6), "sb_out": sb_out,
                "at": t, "end": t + dur + hold, "hold": hold,
                "f_at": frame(t), "f_end": frame(t + dur + hold),
                "layout": p["layout"], "frame_pct": p["frame_pct"], "audio": p["audio"],
                "duotone_until": p["duotone_until"] if i == 0 else None,
                "note": note, "label": note if p.get("show_labels") else None,
                "info": p["info"],
            }
            out.append(rec)
            t += dur + hold
    return out


# ───────────────────────── 配乐 ─────────────────────────
def build_music(clips: list[dict]) -> dict:
    sections = [
        {"bars": [1, 4], "section": "ambience", "desc": "无配乐，开机嗡声和风扇"},
        {"bars": [5, 8], "section": "intro_kick", "desc": "底鼓进入，第 7 小节加军鼓", "snare_from_bar": 7},
        {"bars": [9, 21], "section": "groove", "desc": "主节奏和贝斯"},
        {"bars": [22, 27], "section": "drop", "desc": "主旋律全开"},
        {"bars": [28, 54], "section": "main", "desc": "主律动，原片有声时压低 12 dB"},
        {"bars": [55, 72], "section": "halftime_hats", "desc": "半拍切，hi-hat 加密"},
        {"bars": [73, 81], "section": "pad", "desc": "只剩铺底和底鼓，第 79 小节主旋律回归", "melody_bar": 79},
        {"bars": [82, 83], "section": "end", "desc": "最后一个音和屏幕变黑同时结束"},
    ]
    for s in sections:
        s["start"], s["end"] = bar(s["bars"][0]), bar(s["bars"][1] + 1)

    dropouts = [
        {"start": bar(21, 4), "end": bar(22), "why": "第 21 小节最后一拍静一拍"},
        # 原片轴体拆开的时刻未逐帧核对，先放在第 37 小节第一拍，审片时对齐。
        {"start": bar(37), "end": bar(37, 2), "why": "C4D 轴体拆开，配乐抽空一拍", "verify": True},
    ]
    ducks = []
    for key in [p["key"] for p in PROJECTS]:
        cs = [c for c in clips if c["project"] == key]
        ducks.append({"project": key, "start": cs[0]["at"], "end": cs[-1]["end"], "gain_db": -12,
                      "conditional": cs[0]["audio"] == "music_bed_only_else_mute"})
    return {"sections": sections, "dropouts": dropouts, "ducks": ducks,
            "last_note": bar(83, 4), "tail": DURATION - bar(83, 4)}


# ───────────────────────── 音效 ─────────────────────────
def build_sfx(dialogue: list[dict]) -> list[dict]:
    dl = {d["id"]: d for d in dialogue}
    out = []

    def s(t, name, gain=-10, dur=None, **args):
        rec = {"t": t, "name": name, "gain_db": gain}
        if dur is not None:
            rec["dur"] = dur
        if args:
            rec["args"] = args
        out.append(rec)

    def chars(did, name, gain):
        d = dl[did]
        for ch, t in zip(d["text"], d["char_times"]):
            if not ch.isspace():
                s(t, name, gain)

    # 第一幕
    s(0.0, "startup_hum", -10, dur=bar(3))
    s(0.0, "fan", -24, dur=bar(9), loop=True)
    chars("D1", "type_soft", -14)
    s(bar(4, 4), "ding", -8)
    s(bar(5), "beep_di", -12)
    s(bar(7, 3), "keycap_click", -8)
    s(bar(8), "up_sweep", -10, dur=BAR)
    s(bar(9), "land_soft", -12)
    # 第二幕
    s(bar(10, 2), "swoosh", -10)
    chars("D3", "key_soft", -16)
    s(bar(12, 2), "enter_thud", -8)
    t = bar(12, 3)
    while t < bar(13, 3):
        s(t, "tick", -22)
        t += BEAT / 4
    s(bar(15), "snap", -8)
    s(bar(15, 3), "export_whoosh", -10)
    chars("D5", "key_soft", -16)
    s(bar(17, 2), "gen_rise", -14, dur=bar(18) - bar(17, 2))
    s(bar(18), "paper_flip", -12)
    s(bar(19), "paper_pa", -8)
    s(bar(19, 3), "scrub", -12, dur=bar(20, 4) - bar(19, 3), pitch_follows="playhead_speed")
    s(bar(21, 2), "ding", -6)
    # 第三幕
    s(bar(22), "swipe", -10)
    s(bar(24, 3), "page_curl", -10)
    s(bar(26, 3), "fall_whoosh", -8, dur=bar(28) - bar(26, 3))
    s(bar(28), "land_soft", -10)
    # 第四幕
    s(bar(28), "paper_tear", -12)
    for b in (2, 3, 4):
        s(bar(28, b), "paper_fold", -10)
    s(bar(29), "water", -16, dur=bar(30) - bar(29), loop=True)
    s(bar(30), "chah", -8)
    s(bar(35), "keycap_mech", -4)
    s(bar(39), "footstep", -14)
    s(bar(39, 2), "footstep", -14)
    s(bar(39, 4), "chair_creak", -12)
    s(bar(45), "engine_approach", -14, dur=BAR)
    s(bar(45, 3), "stopwatch_click", -8)
    s(bar(47), "engine_pass", -10)
    s(bar(50), "box_push", -12, dur=beats(2))
    s(bar(50, 3), "tape_rip", -8)
    # 第五幕
    s(bar(58), "slate", -4)
    for b in (1, 2, 3, 4):
        s(bar(61, b), "boing", -10)
    for b in (1, 2, 3):
        s(bar(64, b), "da", -10)
    s(bar(67), "impact", -4)
    for t in (bar(69, 3), bar(70), bar(70, 3)):
        s(t, "page_turn", -10)
    s(bar(71), "beep_du", -12)
    s(bar(72), "down_sweep", -10, dur=BAR)
    # 第六幕
    s(bar(73, 3), "keycap_click", -8)
    chars("D9", "key_hop", -10)
    s(bar(77), "enter_thud", -6)
    s(bar(77, 2), "ding", -6)
    s(bar(78, 2), "beep_di", -12)
    s(bar(83), "footstep", -16)
    s(bar(83, 2), "footstep", -16)
    s(bar(83, 4), "screen_off", -10)
    s(bar(83, 4), "lamp_click", -12)
    return sorted(out, key=lambda r: r["t"])


# ───────────────────────── 小方动作请求 ─────────────────────────
# 每条请求覆盖 [t0, t1)。带冲击的动作用 args.hit 标出接触时刻（默认 t1）。
# 这里只写“做什么、在哪”，关键帧由 mascot/solver.py 展开。
def build_mascot() -> list[dict]:
    reqs = []

    def m(t0, t1, action, zone="free", space=None, **args):
        reqs.append({"t0": t0, "t1": t1, "action": action, "zone": zone,
                     "space": space, "args": args})

    # 第一幕：desk 是真实书桌，screen 是显示器内部
    m(0.0, bar(5), "hidden", "off", "desk")
    m(bar(5), bar(5, 2), "peek", space="screen", frm="behind_bubble")
    m(bar(5, 2), bar(5, 3), "blink", space="screen", count=1)
    m(bar(5, 3), bar(6, 2), "read", space="screen", target="bubble")
    m(bar(6, 2), bar(6, 3), "nod", space="screen")
    m(bar(6, 3), bar(7), "push", space="screen", target="bubble")
    m(bar(7), bar(7, 3), "jump", space="desk", frm="screen", to="keyboard")
    m(bar(7, 3), bar(7, 4), "land", space="desk", on="keycap")
    m(bar(7, 4), bar(8), "wave", space="desk", toward="screen")
    m(bar(8), bar(8, 3), "run", space="desk", steps=2, to="screen")
    m(bar(8, 3), bar(9), "dive", space="desk", into="screen")
    # 第二幕：studio
    m(bar(9), bar(9, 2), "land", space="studio")
    m(bar(9, 2), bar(10), "walk", space="studio", to="claude")
    m(bar(10), bar(10, 3), "drag", space="studio", item="task_card", hit=bar(10, 2))
    m(bar(10, 3), bar(11), "carry_walk", space="studio", item="task_card", to="chatgpt")
    m(bar(11), bar(11, 3), "push", space="studio", target="chatgpt.input", item="task_card")
    m(bar(11, 3), bar(12, 1, 0.5), "type_hop", space="studio", dialogue="D3", hops="eighth")
    m(bar(12, 1, 0.5), bar(12, 3), "press", space="studio", key="enter", hit=bar(12, 2))
    m(bar(12, 3), bar(13, 3), "watch", space="studio", target="chatgpt.reply")
    m(bar(13, 3), bar(14), "grab", space="studio", item="reply_strip")
    m(bar(14), bar(14, 2), "walk", space="studio", to="photoshop")
    m(bar(14, 2), bar(15), "drag", space="studio", item="mv_image", hit=bar(15))
    m(bar(15), bar(15, 2), "watch", space="studio", target="photoshop.canvas")
    m(bar(15, 2), bar(15, 4), "press", space="studio", key="export", hit=bar(15, 3))
    m(bar(15, 4), bar(16), "watch", space="studio", target="flying_image")
    m(bar(16), bar(16, 2), "catch", space="studio", item="image", hit=bar(16))
    m(bar(16, 2), bar(16, 3), "toss", space="studio", into="jimeng.ref_slot")
    m(bar(16, 3), bar(17, 2), "type_hop", space="studio", dialogue="D5", hops="eighth")
    m(bar(17, 2), bar(18), "watch", space="studio", target="jimeng.progress")
    m(bar(18), bar(18, 4), "walk_through", space="studio", layers=4, parallax=0.6)
    m(bar(18, 4), bar(19), "catch", space="studio", item="thumbnail", hit=bar(19))
    m(bar(19), bar(19, 3), "place", space="studio", item="thumbnail", on="jianying.timeline")
    m(bar(19, 3), bar(20, 4), "drag", space="studio", item="playhead", lever=True)
    m(bar(20, 4), bar(21, 2), "press", space="studio", key="export", hit=bar(21))
    m(bar(21, 2), bar(21, 3), "watch", space="studio", target="claude.notify")
    m(bar(21, 3), bar(21, 4), "turn", space="studio", to="camera")
    m(bar(21, 4), bar(22), "freeze", space="studio")
    # 第三幕：page 是 PPT 页面空间
    m(bar(22), bar(24), "look_up", space="page", corner="bl", scale="small")
    m(bar(24), bar(24, 3), "walk", space="page", to="corner_br")
    m(bar(24, 3), bar(26), "lift", space="page", item="page_corner")
    m(bar(26), bar(26, 3), "jump", space="page", into="gap")
    m(bar(26, 3), bar(28), "fall", space="page", land=bar(28))
    # 第四幕
    m(bar(28), bar(28, 2), "tear", space="page", item="paper")
    m(bar(28, 2), bar(29), "fold", space="page", hits=[bar(28, 2), bar(28, 3), bar(28, 4)])
    m(bar(29), bar(29, 2), "place", space="page", item="boat", on="line_2px")
    m(bar(29, 2), bar(29, 3), "push", space="page", target="boat")
    m(bar(29, 3), bar(29, 4), "walk", space="page", to="zone:col1-2")
    m(bar(29, 4), bar(34), "sit", "col1-2", "page", pose="hug_knees")
    m(bar(34), bar(34, 3), "jump", space="page", onto="esc_key")
    m(bar(34, 3), bar(35), "press", space="page", key="esc", both_hands=True, hit=bar(35))
    m(bar(35), bar(39), "sit", "col11-12", "page")
    m(bar(39), bar(39, 3), "walk", space="page", to="bench")
    m(bar(39, 3), bar(40), "sit_down", space="page", on="bench", facing="away", hit=bar(39, 4))
    m(bar(40), bar(45), "sit", "below", "page", on="bench", facing="away")
    m(bar(45), bar(45, 2), "crouch", space="page", at="start_line")
    m(bar(45, 2), bar(46), "stopwatch", space="page", hit=bar(45, 3))
    m(bar(46), bar(47), "idle", "col11-12", "page")
    m(bar(47), bar(47, 2), "sway", "col11-12", "page", cause="car_wind")
    m(bar(47, 2), bar(50), "idle", "col11-12", "page")
    m(bar(50), bar(50, 3), "push", space="page", target="box")
    m(bar(50, 3), bar(50, 4), "rip", space="page", item="tape", hit=bar(50, 3))
    m(bar(50, 4), bar(51), "open", space="page", item="box_lid", hit=bar(51))
    m(bar(51), bar(55), "sit", "col1-2", "page")
    # 第五幕：concept
    m(bar(55), bar(56), "walk", space="concept", to="white_band")
    m(bar(56), bar(57, 3), "watch", space="concept", target="dashed_frames")
    m(bar(57, 3), bar(58), "slate", space="concept", hit=bar(58))
    m(bar(58), bar(60), "hidden", "off", "concept")
    m(bar(60), bar(60, 4), "idle", space="concept")
    m(bar(60, 4), bar(62), "hop", space="concept", hits=[bar(61, b) for b in (1, 2, 3, 4)])
    m(bar(62), bar(63), "idle", space="concept", inside="panel_4")
    m(bar(63), bar(64), "wave", space="concept", toward="digital_human", mirrored=True)
    m(bar(64), bar(66), "idle", "col1-2", "concept")
    m(bar(66), bar(66, 3), "idle", space="concept")
    m(bar(66, 3), bar(67), "pose", space="concept", name="skill", hit=bar(67))
    m(bar(67), bar(69), "hidden", "off", "concept")
    m(bar(69), bar(69, 2), "walk", space="concept", to="mockup")
    m(bar(69, 2), bar(70, 4), "flip", space="concept", hits=[bar(69, 3), bar(70), bar(70, 3)])
    m(bar(70, 4), bar(71, 3), "freeze", space="concept", eyes="wide", hit=bar(71))
    m(bar(71, 3), bar(72), "blink", space="concept", count=2)
    m(bar(72), bar(73), "idle", space="concept", at="center")
    # 第六幕：回到书桌
    m(bar(73), bar(73, 3), "jump", space="desk", frm="screen", to="keyboard")
    m(bar(73, 3), bar(73, 4), "land", space="desk", on="keycap")
    m(bar(73, 4), bar(75), "look", space="desk", target="lamp")
    m(bar(75), bar(76), "walk", space="desk", to="key_start")
    m(bar(76), bar(76, 4, 0.5), "type_hop", space="desk", dialogue="D9", hops="chars")
    m(bar(76, 4, 0.5), bar(77, 2), "press", space="desk", key="enter", hit=bar(77))
    m(bar(77, 2), bar(78), "watch", space="desk", target="claude.reply")
    m(bar(78), bar(78, 2), "turn", space="desk", to="camera")
    m(bar(78, 2), bar(78, 3), "nod", space="desk")
    m(bar(78, 3), bar(79), "idle", space="desk")
    m(bar(79), bar(82), "sit", space="desk", on="monitor_stand", facing="side")
    m(bar(82), bar(83), "wave", space="desk", toward="camera")
    m(bar(83), bar(83, 3), "walk", space="desk", to="behind_screen")
    m(bar(83, 3), DURATION, "hidden", "off", "desk")
    return reqs


# ───────────────────────── PPT 页面与角标 ─────────────────────────
# 概念样例 C1–C4：封面页 1 小节 + 控制过程页 2 小节。文字和图片都来自原稿，不另行生成。
_IMG = lambda f, *box: {"file": f, "box": list(box)}
CONCEPTS = [
    {"code": "C1", "bar": 57, "cover": "p19", "process": "p20", "title": "AI 真人剧情短剧",
     "en": ["LIVE-ACTION", "DRAMA"], "line": "30 秒一场戏，同一演员 6 个镜头。",
     "steps": [["01", "CHARACTER SHEET", "角色设定"], ["02", "STORYBOARD", "分镜 · 6 镜"],
               ["03", "ITERATIONS", "迭代 v1 → 终版"]],
     "images": [_IMG("p20_3bb78d87.jpg", 0.073, 0.269, 0.246, 0.604),
                _IMG("p20_ff79fb55.png", 0.415, 0.269, 0.169, 0.604),
                _IMG("p20_5a0f1bae.png", 0.721, 0.269, 0.167, 0.604)]},
    {"code": "C2", "bar": 60, "cover": "p21", "process": "p22", "title": "AI 漫剧 / 动态漫画",
     "en": ["MOTION", "COMIC"], "line": "4 格分镜 → 动态化。",
     "steps": [["01", "PANELS", "4 格分镜"], ["02", "STYLE LOCK", "角色与画风统一"],
               ["03", "STATIC → MOTION", "动态化前后对比"]],
     "images": [_IMG("p22_c2ef0154.jpg", 0.05, 0.269, 0.292, 0.532),
                _IMG("p22_806e61ed.jpg", 0.354, 0.269, 0.292, 0.517),
                _IMG("p22_6a7eae63.jpg", 0.658, 0.269, 0.292, 0.546)]},
    {"code": "C3", "bar": 63, "cover": "p23", "process": "p24", "title": "AI 数字人口播",
     "en": ["DIGITAL", "HUMAN"], "line": "同一数字人，3 种场景 / 语种。",
     "steps": [["01", "AVATAR", "数字人设定"], ["02", "SCENES", "3 种场景"], ["03", "LANGUAGES", "3 种语种"]],
     "images": [_IMG("p24_a4947828.png", 0.05, 0.269, 0.9, 0.558)]},
    {"code": "C4", "bar": 66, "cover": "p25", "process": "p26", "title": "AI 游戏宣传视频",
     "en": ["GAME", "TRAILER"], "line": "角色 + 场景 + 技能特写，15 秒。",
     "steps": [["01", "CHARACTER", "角色设定"], ["02", "ENVIRONMENT", "场景概念"], ["03", "SKILL SHOTS", "技能特写分镜"]],
     "images": [_IMG("p26_6d7719f7.png", 0.05, 0.269, 0.9, 0.558)]},
]


def build_pages() -> list[dict]:
    info = {p["key"]: p["info"] for p in PROJECTS}
    # 页码对应原稿 D:\ai创意-output\portfolio.pptx（29 页）。图片由 tools/pptx_inventory.py
    # 拷到 assets/ppt/，box = [左, 上, 宽, 高]，单位是页面宽高的比例，取自原稿。
    rows = [
        ("p01", bar(22), bar(26), "cover", {"title": "AI CREATIVE PORTFOLIO — 2026",
                                           "sub": "AI 驱动创意，让想象落地成作品。", "name": "黎富城"}),
        ("p03", bar(26), bar(28), "toc", {"items": ["01", "02", "03", "04", "05", "C1", "C2", "C3", "C4", "C5"]}),
        ("p04", bar(28), bar(30), "mv_info", {}),
        ("p06", bar(30), bar(34), "film", {"project": "mv", "info": info["mv"]}),
        ("p07", bar(34), bar(35), "section", {"title": ["3D", "MOTION"], "floor": "checker"}),
        ("p09", bar(35), bar(39), "film", {"project": "c4d", "info": info["c4d"]}),
        ("p10", bar(39), bar(40), "section", {"title": ["DOCU–", "MENTARY"]}),
        ("p12", bar(40), bar(45), "film", {"project": "docu", "info": info["docu"]}),
        ("p13", bar(45), bar(46), "section", {"title": ["T", "V", "C"]}),
        ("p15", bar(46), bar(50), "film", {"project": "tvc", "info": info["tvc"]}),
        ("p16", bar(50), bar(51), "section", {"title": ["E–", "COMMERCE"], "phone_mockup": True}),
        ("p18", bar(51), bar(55), "film", {"project": "ecom", "info": info["ecom"]}),
        ("part2", bar(55), bar(57), "part", {"title": "PART 2 · CONCEPT", "sub": "概念样例 · 为展示能力而创作"}),
    ]
    for c in CONCEPTS:
        b0 = c["bar"]
        rows.append((c["cover"], bar(b0), bar(b0 + 1), "concept_section",
                     {k: c[k] for k in ("code", "title", "en", "line")}))
        rows.append((c["process"], bar(b0 + 1), bar(b0 + 3), "concept_sample",
                     {k: c[k] for k in ("code", "title", "steps", "images")}))
    rows.append(("p27", bar(69), bar(70), "deck_concept",
                 {"code": "C5", "title": "AI PPT 制作",
                  "line": "本作品集即案例：基于 Claude 完成的 AI PPT 制作实践，\n涵盖 设计系统、版式 与 制作流程 的完整思路与方法。",
                  "images": [{"file": "p27_5751a8fe.png", "box": [0.36, 0.21, 0.599, 0.572]}]}))
    rows.append(("p28", bar(70), bar(72), "deck_system",
                 {"code": "C5", "swatches": ["#1A3CFF", "#0A0A0A", "#FFFFFF", "#EDEDED", "#8A8A8A"],
                  "images": [{"file": "p28_2870e82e.png", "box": [0.354, 0.0, 0.646, 1.0]}]}))
    rows.append(("p29", bar(79), bar(83, 4), "end",
                 {"name": "黎富城", "role": "AI 视频创作 + 剪辑", "contact": "微信同号 18176794659"}))
    return [{"page": p, "start": s, "end": e, "kind": k, **a} for p, s, e, k, a in rows]


def build_badges() -> list[dict]:
    return [
        {"name": "concept", "text": "CONCEPT · 概念样例", "pos": "bottom-right",
         "start": bar(55), "end": bar(73), "bars": [55, 72]},
        # 2-4 即梦展开的场景使用概念样例关键帧
        {"name": "concept", "text": "CONCEPT", "pos": "corner", "start": bar(18), "end": bar(19)},
    ]


# ───────────────────────── 组装 ─────────────────────────
def fill_mascot_gaps(reqs: list[dict]) -> tuple[list[dict], list[str]]:
    """请求之间若有缝，用上一条的 zone/space 补 idle，并报告。"""
    reqs = sorted(reqs, key=lambda r: r["t0"])
    out, notes, t = [], [], 0.0
    prev = {"zone": "off", "space": "desk"}
    for r in reqs:
        if r["t0"] > t + 1e-9:
            notes.append(f"小方 {t:.3f}–{r['t0']:.3f} 无请求，补 idle")
            out.append({"t0": t, "t1": r["t0"], "action": "idle", "zone": prev["zone"],
                        "space": prev["space"], "args": {"auto": True}})
        out.append(r)
        t, prev = r["t1"], r
    if t < DURATION - 1e-9:
        notes.append(f"小方 {t:.3f}–{DURATION:.3f} 无请求，补 idle")
        out.append({"t0": t, "t1": DURATION, "action": "idle", "zone": prev["zone"],
                    "space": prev["space"], "args": {"auto": True}})
    return out, notes


def build() -> tuple[dict, list[str]]:
    dialogue = build_dialogue()
    clips = build_clips()
    mascot, gap_notes = fill_mascot_gaps(build_mascot())
    tl = {
        "meta": {"bpm": BPM, "fps": FPS, "beat": BEAT, "bar": BAR, "bars": BARS,
                 "duration": DURATION, "frames": frame(DURATION), "grid": GRID,
                 "colors": {"white": "#FFFFFF", "black": "#0A0A0A", "blue": "#1A3CFF",
                            "light": "#EDEDED", "mid": "#8A8A8A", "mascot": "#D97757"},
                 "source_dir": str(SRC_DIR)},
        "shots": build_shots(),
        "dialogue": dialogue,
        "ui": build_ui(),
        "clips": clips,
        "music": build_music(clips),
        "sfx": build_sfx(dialogue),
        "mascot": mascot,
        "zones": ZONES,
        "pages": build_pages(),
        "badges": build_badges(),
    }
    return tl, gap_notes


# ───────────────────────── 校验 ─────────────────────────
def check(tl: dict) -> tuple[list[str], list[str]]:
    err, warn = [], []
    shots, clips = tl["shots"], tl["clips"]

    # 1. 镜头首尾相接，覆盖全片
    if shots[0]["start"] != 0.0:
        err.append("[1] 第一个镜头不从 0 开始")
    if abs(shots[-1]["end"] - DURATION) > 1e-9:
        err.append(f"[1] 最后一个镜头结束于 {shots[-1]['end']}，应为 {DURATION}")
    for a, b in zip(shots, shots[1:]):
        if abs(a["end"] - b["start"]) > 1e-9 or a["f1"] != b["f0"]:
            err.append(f"[1] {a['id']} 与 {b['id']} 之间有缝或重叠")
    for s in shots:
        if s["f1"] <= s["f0"]:
            err.append(f"[1] {s['id']} 时长为零")
    if tl["meta"]["frames"] != 4669:
        err.append(f"[1] 总帧数 {tl['meta']['frames']} ≠ 4669")

    # 2. 剪辑点落在拍点，取整误差 ≤ 0.5 帧
    cuts = [(s["id"], s["start"]) for s in shots] + [(s["id"] + "/end", s["end"]) for s in shots]
    cuts += [(c["id"], c["at"]) for c in clips] + [(c["id"] + "/end", c["end"]) for c in clips]
    for name, t in cuts:
        if not on_grid(t, 1):
            err.append(f"[2] 剪辑点 {name} @ {t:.4f}s 不在拍点上")
        if abs(frame(t) - t * FPS) > 0.5 + 1e-9:
            err.append(f"[2] 剪辑点 {name} 取整误差超过半帧")

    # 3. clip 出入点在源时长内
    for c in clips:
        dur = next(v["dur"] for v in SOURCES.values() if v["file"] == c["src"])
        if not (0 <= c["in"] < c["out"] <= dur - 0.5 / FPS):
            err.append(f"[3] {c['id']} {c['in']}–{c['out']} 超出源时长 {dur}")
        if abs(c["out"] - c["sb_out"]) > 0.4:
            warn.append(f"[3] {c['id']} 出点 {c['out']:.3f} 与分镜 {c['sb_out']} 相差 > 0.4 s")

    # 4. TVC 禁用时段
    for c in clips:
        if c["project"] != "tvc":
            continue
        for a, b in TVC_FORBIDDEN:
            if c["in"] < b and c["out"] > a:
                err.append(f"[4] {c['id']} {c['in']}–{c['out']} 落入禁用时段 {a}–{b}")

    # 5. 作品播放期间小方的动作与位置
    layouts = {p["key"]: p["layout"] for p in PROJECTS}
    for key in layouts:
        cs = [c for c in clips if c["project"] == key]
        p0, p1 = cs[0]["at"], cs[-1]["end"]
        for r in tl["mascot"]:
            if r["t1"] <= p0 + 1e-9 or r["t0"] >= p1 - 1e-9:
                continue
            ok_zone = r["zone"] in ("col1-2", "col11-12", "off") or (
                r["zone"] == "below" and layouts[key] == "9:16")
            if r["action"] not in PLAYBACK_ACTIONS or not ok_zone:
                err.append(f"[5] {key} 播放中（{p0:.3f}–{p1:.3f}）小方 {r['action']}@{r['zone']} "
                           f"{r['t0']:.3f}–{r['t1']:.3f} 违规")

    # 6. 概念区每帧带 CONCEPT 角标
    f0, f1 = frame(bar(55)), frame(bar(73))
    covered = set()
    for b in tl["badges"]:
        if b["name"] == "concept" and b["pos"] == "bottom-right":
            covered.update(range(frame(b["start"]), frame(b["end"])))
    missing = [f for f in range(f0, f1) if f not in covered]
    if missing:
        err.append(f"[6] 概念区 {len(missing)} 帧缺少 CONCEPT 角标（首帧 {missing[0]}）")

    # 附加：所有事件在全片范围内；音效落在 1/16 网格；页面不重叠；配乐段连续
    for k in ("dialogue", "sfx"):
        for r in tl[k]:
            if not (0 <= r["t"] < DURATION):
                err.append(f"[+] {k} @ {r['t']} 超出全片")
    for r in tl["sfx"]:
        if not on_grid(r["t"], 8):
            warn.append(f"[+] 音效 {r['name']} @ {r['t']:.4f}s 不在 1/32 拍网格")
    pg = sorted(tl["pages"], key=lambda p: p["start"])
    for a, b in zip(pg, pg[1:]):
        if b["start"] < a["end"] - 1e-9:
            err.append(f"[+] 页面 {a['page']} 与 {b['page']} 重叠")
    secs = tl["music"]["sections"]
    if secs[0]["bars"][0] != 1 or secs[-1]["bars"][1] != BARS or any(
            a["bars"][1] + 1 != b["bars"][0] for a, b in zip(secs, secs[1:])):
        err.append("[+] 配乐段落不连续")
    for d in tl["music"]["dropouts"]:
        if d.get("verify"):
            warn.append(f"[+] 配乐抽空 @ {d['start']:.3f}s 需审片对齐：{d['why']}")
    ms = tl["mascot"]
    for a, b in zip(ms, ms[1:]):
        if abs(a["t1"] - b["t0"]) > 1e-9:
            err.append(f"[+] 小方请求 {a['action']}→{b['action']} 在 {a['t1']:.3f} 处不连续")
    for r in ms:
        hit = r["args"].get("hit")
        if hit is not None and not (r["t0"] - 1e-9 <= hit <= r["t1"] + 1e-9):
            err.append(f"[+] 小方 {r['action']} 的 hit {hit:.3f} 不在 {r['t0']:.3f}–{r['t1']:.3f} 内")
    return err, warn


# ───────────────────────── 入口 ─────────────────────────
def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="只校验，不导出")
    a = ap.parse_args()

    tl, gap_notes = build()
    err, warn = check(tl)
    warn = gap_notes + warn

    m = tl["meta"]
    print(f"{m['bars']} 小节 · {m['duration']} s · {m['frames']} 帧 · "
          f"{len(tl['shots'])} 镜头 · {len(tl['clips'])} 片段 · {len(tl['sfx'])} 音效 · "
          f"{len(tl['mascot'])} 条小方请求")
    for w in warn:
        print("  警告", w)
    for e in err:
        print("  错误", e)
    if err:
        print(f"校验失败：{len(err)} 个错误")
        return 1
    print("校验通过（1–6 项与附加项）")

    if not a.check:
        BUILD.mkdir(parents=True, exist_ok=True)
        path = BUILD / "timeline.json"
        path.write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"已导出 {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
