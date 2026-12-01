"""
小方动作求解器：timeline.json 的 mascot 请求 → build/mascot.json（逐帧烘焙）。

流程
  1. 按时间顺序逐条请求调用 actions.py 的生成函数，传入上一段的末状态。
  2. 补全：起点连续键、未写通道半拍内松弛回中性、离散通道复位、物品继承。
  3. 末状态 = 本段各通道在 t1 的取值，交给下一段。
  4. 逐帧烘焙（4669 帧）：接触帧取接触时刻的精确姿态；叠加按拍呼吸与自动眨眼。
  5. 校验：覆盖、作品播放规则、接触点网格、瞬移位置、逐帧跳变。

Blender 只读逐帧值，不做插值，保证与这里看到的完全一致。

用法
  python production/mascot/solver.py           校验并写出 build/mascot.json
  python production/mascot/solver.py --check   只校验
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from bisect import bisect_right
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from timeline import BEAT, BUILD, DURATION, FPS, frame, on_grid  # noqa: E402
from actions import (ACTIONS, ANGLES, CARRY, CONT, DISC, NEUTRAL,  # noqa: E402
                     PLAYBACK_OK, Ctx, ease)

RELAX = tuple(ch for ch in CONT if ch not in ("u", "fw"))
RESET_SCALE_SPACES = {"desk", "screen", "studio"}
EPS = 1e-9

# 逐帧跳变阈值（单帧变化超过即警告）
POP = {"z": 0.9, "x": 0.6, "y": 0.6, "sq": 0.3, "s": 0.4, "pitch": 40, "roll": 60,
       "yaw": 60, "arm_l": 120, "arm_r": 120, "leg_l": 60, "leg_r": 60}


# ───────────────────────── 关键帧求值 ─────────────────────────
def eval_keys(keys: list[list], t: float):
    if t <= keys[0][0]:
        return keys[0][1]
    if t >= keys[-1][0]:
        return keys[-1][1]
    i = bisect_right([k[0] for k in keys], t) - 1
    (ta, va, e), (tb, vb, _) = keys[i], keys[i + 1]
    if e == "const" or not isinstance(va, (int, float)) or va is None:
        return va
    return va + (vb - va) * ease(e, (t - ta) / (tb - ta))


def _clean(keys: list[list], t0: float, t1: float) -> list[list]:
    """排序、夹到段内、同一时刻保留最后写入的。"""
    out: dict[float, list] = {}
    for t, v, e in keys:
        t = round(min(max(t, t0), t1), 9)
        out[t] = [t, v, e]
    return [out[t] for t in sorted(out)]


def _neutral(ch: str, state: dict, base_s: float):
    if ch == "s":
        return base_s
    if ch in ANGLES:        # 段间状态已归一到 ±180°，直接回 0
        return 0.0
    return NEUTRAL[ch]


# ───────────────────────── 求解 ─────────────────────────
def solve(tl: dict) -> tuple[list[dict], list[str], list[str]]:
    dialogue = {d["id"]: d for d in tl["dialogue"]}
    # 镜头切点和 PPT 翻页都是硬切，允许瞬移
    shot_starts = ({round(s["start"], 9) for s in tl["shots"]}
                   | {round(p["start"], 9) for p in tl["pages"]})
    err, warn = [], []
    state = dict(NEUTRAL, vis=0, at=None, face="camera", space=None, base_s=1.0)
    segs = []

    for i, r in enumerate(tl["mascot"]):
        if r["action"] not in ACTIONS:
            err.append(f"[M2] 第 {i} 条：未知动作 {r['action']}")
            continue
        space_change = state["space"] is not None and r["space"] != state["space"]
        base_s = state["base_s"]
        if space_change and r["space"] in RESET_SCALE_SPACES:
            base_s = 1.0
        c = Ctx(r, state, dialogue)
        ACTIONS[r["action"]](c)
        if c.base_s is not None:
            base_s = c.base_s
        t0, t1 = c.t0, c.t1
        cut = c.cut or space_change or state["vis"] == 0

        # 位置：瞬移 / 位移 / 原地
        here = state["at"] if (state["at"] and not space_change) else f"{r['space']}:entry"
        teleport = False
        if c.loc and c.loc != here:
            teleport = state["at"] is not None and not cut
            here = c.loc
        a_from, a_to = here, (c.travel or here)
        if teleport and round(t0, 9) not in shot_starts:
            warn.append(f"[M6] {t0:.3f}s {r['action']}：从 {state['at']} 瞬移到 {c.loc}，不在镜头切点")
        if teleport:
            cut = True

        # 朝向
        f_from = state["face"]
        f_to = c.face or f_from
        if f_to != f_from and not cut:
            fd = c.face_dur or min(BEAT / 2, t1 - t0)
            c.keys["fw"] = [[t0, 0.0, "inout"], [t0 + fd, 1.0, "const"]]
        else:
            f_from = f_to
            c.keys["fw"] = [[t0, 1.0, "const"]]
        if "u" not in c.keys:
            c.keys["u"] = [[t0, 1.0, "const"]]

        # 连续通道：起点键 + 松弛
        relax_end = min(t0 + BEAT / 2, t1)
        for ch in RELAX:
            n = _neutral(ch, state, base_s)
            ks = c.keys.get(ch)
            if not ks:
                if cut or abs(state[ch] - n) < 1e-6:
                    c.keys[ch] = [[t0, n, "const"]]
                else:
                    c.keys[ch] = [[t0, state[ch], "inout"], [relax_end, n, "const"]]
            elif not cut and min(k[0] for k in ks) > t0 + EPS:
                ks.insert(0, [t0, state[ch], "inout"])

        # 离散通道复位与物品继承
        for ch in DISC:
            if ch in c.keys:
                continue
            if ch == "hold" and r["action"] in CARRY:
                c.keys[ch] = [[t0, state["hold"], "const"]]
            else:
                c.keys[ch] = [[t0, NEUTRAL[ch], "const"]]
        if state["hold"] and not any(k[1] == state["hold"] for k in c.keys["hold"]):
            c.event(t0, "release", item=state["hold"], auto=True)

        keys = {ch: _clean(ks, t0, t1) for ch, ks in c.keys.items()}

        # 接触点
        contacts = sorted(set(round(h, 9) for h in c.contacts))
        for h in contacts:
            if not (t0 - EPS <= h <= t1 + EPS):
                err.append(f"[M4] {r['action']} 接触点 {h:.3f}s 不在 [{t0:.3f}, {t1:.3f}]")
            if not on_grid(h, 8):
                err.append(f"[M4] {r['action']} 接触点 {h:.4f}s 不在 1/32 拍网格")

        seg = {"i": len(segs), "action": r["action"], "t0": t0, "t1": t1,
               "f0": frame(t0), "f1": frame(t1), "space": r["space"], "zone": r["zone"],
               "args": r.get("args") or {}, "anchor_from": a_from, "anchor_to": a_to,
               "face_from": f_from, "face_to": f_to, "base_s": base_s, "cut": cut,
               "calm": c.calm, "calm_period": c.calm_period, "blinks": c.blinks,
               "contacts": contacts, "events": sorted(c.events, key=lambda e: e["t"]),
               "keys": keys}
        segs.append(seg)

        # 末状态
        new = {ch: eval_keys(keys[ch], t1) for ch in CONT + DISC}
        for ch in ANGLES:    # 转过整圈后归一，视觉不变，后续不会倒转
            new[ch] = (new[ch] + 180.0) % 360.0 - 180.0
        new.update(at=a_to, face=f_to, space=r["space"], base_s=base_s)
        state = new

    return segs, err, warn


# ───────────────────────── 烘焙 ─────────────────────────
def blink_times() -> list[float]:
    """全局自动眨眼：每 7 拍一次，起点第 2 拍，取整到帧。"""
    out, t = [], 2 * BEAT
    while t < DURATION:
        out.append(frame(t) / FPS)
        t += 7 * BEAT
    return out


def bake(segs: list[dict]) -> tuple[list[list], dict]:
    nframes = frame(DURATION)
    contact_frames: dict[int, tuple[float, int]] = {}
    for s in segs:
        for h in s["contacts"]:
            contact_frames.setdefault(frame(h), (h, s["i"]))
    blinks = blink_times()
    starts = [s["f0"] for s in segs]
    rows = []
    for n in range(nframes):
        si = bisect_right(starts, n) - 1
        t = n / FPS
        if n in contact_frames:              # 接触帧取接触时刻的姿态
            t, si = contact_frames[n]
        s = segs[si]
        v = {ch: eval_keys(s["keys"][ch], t) for ch in CONT + DISC}
        if s["calm"] and v["vis"]:
            ph = (t % s["calm_period"]) / s["calm_period"]
            v["sq"] *= 1 - s["calm"] * max(0.0, 1 - ph * 4) ** 2
        if s["blinks"] and v["vis"]:
            for tb in blinks:
                if s["t0"] + 3 / FPS <= tb < s["t1"] - 3 / FPS and abs(t - tb) < 3 / FPS:
                    v["eye"] = min(v["eye"], abs(t - tb) * FPS / 2.5)
        row = [si] + [round(v[ch], 4) for ch in CONT] + [v[ch] for ch in DISC]
        rows.append(row)
    return rows, contact_frames


# ───────────────────────── 校验 ─────────────────────────
def check(tl: dict, segs: list[dict], rows: list[list], contact_frames: dict,
          err: list[str], warn: list[str]) -> list[str]:
    info = []
    # [M1] 覆盖
    t = 0.0
    for s in segs:
        if abs(s["t0"] - t) > EPS:
            err.append(f"[M1] {t:.3f}s 与 {s['t0']:.3f}s 之间有缝或重叠")
        t = s["t1"]
    if abs(t - DURATION) > EPS:
        err.append(f"[M1] 末段结束于 {t:.3f}s，全片 {DURATION}s")

    # [M3] 作品播放期间的规则
    windows = []
    for cl in tl["clips"]:
        windows.append((cl["at"], cl["end"], cl["layout"], cl["id"]))
    for s in segs:
        for a, b, layout, cid in windows:
            if s["t0"] < b - EPS and s["t1"] > a + EPS:
                if s["action"] not in PLAYBACK_OK:
                    err.append(f"[M3] {cid} 播放中小方在做 {s['action']} @ {s['t0']:.3f}s")
                ok_zones = {"col1-2", "col11-12", "off"} | ({"below"} if layout == "9:16" else set())
                if s["zone"] not in ok_zones:
                    err.append(f"[M3] {cid} 播放中小方在 zone={s['zone']} @ {s['t0']:.3f}s")
                if s["anchor_from"] != s["anchor_to"]:
                    err.append(f"[M3] {cid} 播放中小方在移动 @ {s['t0']:.3f}s")
    for a, b, layout, cid in windows:
        for n in range(frame(a), frame(b)):
            if rows[n][-1] is not None:
                err.append(f"[M3] {cid} 播放中小方手里拿着 {rows[n][-1]}（帧 {n}）")
                break

    # [M5] 同一帧两个不同接触点
    seen: dict[int, float] = {}
    for s in segs:
        for h in s["contacts"]:
            f = frame(h)
            if f in seen and abs(seen[f] - h) > EPS:
                err.append(f"[M5] 帧 {f} 有两个接触点 {seen[f]:.3f}s / {h:.3f}s")
            seen[f] = h

    # [M7] 逐帧跳变（切点、接触帧、隐藏帧除外）
    idx = {ch: 1 + CONT.index(ch) for ch in POP}
    vis_i = 1 + len(CONT) + DISC.index("vis")
    pops = 0
    for n in range(1, len(rows)):
        entering = rows[n][0] != rows[n - 1][0] and segs[rows[n][0]]["cut"]
        if entering or n in contact_frames or not rows[n][vis_i] or not rows[n - 1][vis_i]:
            continue
        for ch, lim in POP.items():
            d = abs(rows[n][idx[ch]] - rows[n - 1][idx[ch]])
            if ch in ANGLES:
                d = min(d % 360, 360 - d % 360)
            if d > lim:
                pops += 1
                if pops <= 12:
                    s = segs[rows[n][0]]
                    warn.append(f"[M7] 帧 {n}（{s['action']}）{ch} 跳变 {d:.2f} > {lim}")
    if pops > 12:
        warn.append(f"[M7] 另有 {pops - 12} 处跳变未列出")

    # 附加：接触点与音效对齐情况、需要 Blender 布置的锚点
    sfx_frames = {frame(x["t"]) for x in tl["sfx"]}
    contacts = sorted(seen)
    near = sum(1 for f in contacts if {f - 1, f, f + 1} & sfx_frames)
    info.append(f"接触点 {len(contacts)} 个，其中 {near} 个 ±1 帧内有音效")
    anchors: dict[str, set] = {}
    for s in segs:
        for a in (s["anchor_from"], s["anchor_to"], s["face_from"], s["face_to"]):
            if a:
                anchors.setdefault(s["space"], set()).add(a)
    for sp, names in anchors.items():
        info.append(f"锚点 {sp}: {', '.join(sorted(names))}")
    return info


def anchors_needed(segs: list[dict]) -> dict:
    out: dict[str, set] = {}
    for s in segs:
        for a in (s["anchor_from"], s["anchor_to"], s["face_from"], s["face_to"]):
            if a:
                out.setdefault(s["space"], set()).add(a)
    return {k: sorted(v) for k, v in out.items()}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只校验，不写文件")
    ap.add_argument("--timeline", default=str(BUILD / "timeline.json"))
    a = ap.parse_args()

    tl = json.loads(Path(a.timeline).read_text(encoding="utf-8"))
    segs, err, warn = solve(tl)
    if err:
        for e in err:
            print("  错误", e)
        print(f"求解失败：{len(err)} 个错误")
        return 1
    rows, contact_frames = bake(segs)
    info = check(tl, segs, rows, contact_frames, err, warn)

    print(f"小方 {len(segs)} 段 · {len(rows)} 帧 · "
          f"{sum(len(s['contacts']) for s in segs)} 个接触点 · "
          f"{sum(len(s['events']) for s in segs)} 个事件")
    for x in info:
        print("  信息", x)
    for w in warn:
        print("  警告", w)
    for e in err:
        print("  错误", e)
    if err:
        print(f"校验失败：{len(err)} 个错误")
        return 1
    print("校验通过（M1–M7）")
    if a.check:
        return 0

    out = {
        "meta": {"fps": FPS, "beat": BEAT, "duration": DURATION, "frames": len(rows),
                 "units": "小方边长 = 1；x 右 y 前 z 上，相对锚点；角度为度",
                 "row": ["seg"] + list(CONT) + list(DISC),
                 "notes": {
                     "u": "位置 = lerp(锚点(anchor_from), 锚点(anchor_to), u) + (x, y, z)",
                     "fw": "朝向 = slerp(朝向(face_from), 朝向(face_to), fw) 再加 yaw",
                     "face": "camera / away / side 是相对摄像机的方向，其余是锚点名",
                     "sq": "竖直缩放；水平缩放 = 1/sqrt(sq)，保持体积",
                     "s": "整体缩放（已含 base_s）",
                     "zone": "zone:col1-2 等锚点由 Blender 按 12 栏网格放置，面积 ≤ 12%"}},
        "anchors": anchors_needed(segs),
        "zones": tl["zones"],
        "segments": [{k: v for k, v in s.items() if k != "keys"} for s in segs],
        "frames": rows,
    }
    path = BUILD / "mascot.json"
    path.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"已导出 {path}（{path.stat().st_size / 1e6:.2f} MB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
