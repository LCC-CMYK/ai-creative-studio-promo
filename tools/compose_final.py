"""合成无声成片：Blender 帧 + 原片叠加。

  python tools/compose_final.py              全片 → build/final_noaudio.mp4
  python tools/compose_final.py --only mv    只做一个项目（mv c4d docu tvc ecom）到 build/_bl/only_<项目>.mp4

做法：
  - 没有原片的区间，直接把 build/frames/3d 的 PNG 编码成一段。
  - 有原片的 5 个项目区间，在 Blender 帧上叠加原片：框位置和 ui.js 的 filmFrame 一致。
    duotone_until 之前是蓝白双色调（暗部 #1A3CFF，亮部 #FFFFFF），之后硬切回原色。
    c4d 的 hold 在片尾冻结最后一帧。
  - 所有段用同一套编码参数，最后用 concat 拷贝拼接，帧数不会多也不会少。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
SRC = Path(r"D:\ai创意")          # 原片目录，只读
FRAMES = BUILD / "frames" / "3d"
SEG = BUILD / "_bl" / "final_segs"
FPS, W, H = 30, 1920, 1080
ENC = ["-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-crf", "16",
       "-x264-params", "rc-lookahead=10:ref=2", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS)]


def rnd(x):
    return int(x + 0.5)


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        print("ffmpeg 失败：", r.stderr[-1200:])
        sys.exit(1)


def seq_input(f0):
    return ["-framerate", str(FPS), "-start_number", str(f0), "-i", str(FRAMES / "%05d.png")]


def film_box(c):
    """和 ui.js 的 filmFrame 保持一致。"""
    if c["layout"] == "9:16":
        h = rnd(H * c["frame_pct"] / 100)
        w = rnd(h * 9 / 16)
        return (W - w) // 2, 70, w, h
    h = rnd(W * c["frame_pct"] / 100 * 9 / 16 * 0.9)
    w = rnd(h * 16 / 9)
    return (W - w) // 2, 100, w, h


def plain(f0, f1, out):
    run(["ffmpeg", "-loglevel", "error", "-y", *seq_input(f0), "-frames:v", str(f1 - f0), *ENC, str(out)])


def project(clips, out):
    f0, f1 = min(c["f_at"] for c in clips), max(c["f_end"] for c in clips)
    x, y, w, h = film_box(clips[0])
    cmd = ["ffmpeg", "-loglevel", "error", "-y", *seq_input(f0)]
    chains, last = [], "[0:v]"
    for i, c in enumerate(clips, start=1):
        cmd += ["-ss", str(c["in"]), "-t", f"{c['out'] - c['in']:.5f}", "-i", str(SRC / c["src"])]
        t0, t1 = (c["f_at"] - f0) / FPS, (c["f_end"] - f0) / FPS
        hold = c.get("hold") or 0
        pad = f",tpad=stop_mode=clone:stop_duration={hold:.4f}" if hold > 0.01 else ""
        chains.append(f"[{i}:v]fps={FPS},scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h}{pad},"
                      f"setpts=PTS-STARTPTS+{t0:.5f}/TB[c{i}]")
        du = c.get("duotone_until")
        if du:
            tu = du - f0 / FPS
            chains.append(f"[c{i}]split[d{i}][n{i}]")
            chains.append(f"[d{i}]format=gray,format=rgb24,lutrgb=r='26+229*val/255':g='60+195*val/255':b=255[dd{i}]")
            chains.append(f"{last}[dd{i}]overlay={x}:{y}:eof_action=pass:enable='between(t,{t0:.5f},{tu:.5f})'[a{i}]")
            chains.append(f"[a{i}][n{i}]overlay={x}:{y}:eof_action=pass:enable='between(t,{tu:.5f},{t1:.5f})'[o{i}]")
        else:
            chains.append(f"{last}[c{i}]overlay={x}:{y}:eof_action=pass:enable='between(t,{t0:.5f},{t1:.5f})'[o{i}]")
        last = f"[o{i}]"
    cmd += ["-filter_complex", ";".join(chains), "-map", last, "-frames:v", str(f1 - f0), *ENC, str(out)]
    run(cmd)
    return f0, f1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    a = ap.parse_args()
    tl = json.loads((BUILD / "timeline.json").read_text("utf-8"))
    total = tl["meta"]["frames"]
    clips = tl["clips"]
    SEG.mkdir(parents=True, exist_ok=True)

    projects = []
    for c in clips:
        if not projects or projects[-1][0] != c["project"]:
            projects.append((c["project"], []))
        projects[-1][1].append(c)

    if a.only:
        cs = dict(projects)[a.only]
        f0, f1 = project(cs, BUILD / "_bl" / f"only_{a.only}.mp4")
        print(f"{a.only}: 帧 {f0}-{f1 - 1} → build/_bl/only_{a.only}.mp4")
        return 0

    parts, cur = [], 0
    for name, cs in projects:
        f0 = min(c["f_at"] for c in cs)
        f1 = max(c["f_end"] for c in cs)
        if f0 > cur:
            parts.append(("gap", cur, f0, name))
        parts.append(("film", f0, f1, name))
        cur = f1
    if cur < total:
        parts.append(("gap", cur, total, "end"))

    files = []
    for i, (kind, f0, f1, name) in enumerate(parts):
        out = SEG / f"{i:02d}_{kind}_{name}.mp4"
        files.append(out)
        if kind == "gap":
            plain(f0, f1, out)
        else:
            project(dict(projects)[name], out)
        print(f"  {kind:4} {name:5} 帧 {f0}-{f1 - 1}")

    lst = BUILD / "_bl" / "final_concat.txt"
    lst.write_text("\n".join(f"file '{p.as_posix()}'" for p in files), encoding="utf-8")
    final = BUILD / "final_noaudio.mp4"
    run(["ffmpeg", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(final)])
    print(f"完成：{final}（{final.stat().st_size / 1e6:.1f} MB）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
