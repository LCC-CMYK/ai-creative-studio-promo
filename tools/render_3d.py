"""分段渲染 3D 画面：每 25 帧新开一个 Blender 进程，已存在的帧自动跳过，可随时中断后重跑。

  python tools/render_3d.py --list                    只列出要渲染的帧区间和数量
  python tools/render_3d.py --scale 50 --samples 16   预览质量
  python tools/render_3d.py                           全尺寸、32 采样
  python tools/render_3d.py --only 4050 4219          只渲染某个帧区间

只渲染 timeline 里 render == "3d" 的镜头（书桌 / 工作室）。"mix" 镜头是 PPT 页面，由后续的 ffmpeg 合成处理。
界面贴图需要先有：node ui/render.js frames <app> 对每个 app 各跑一次。
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
SEG = 25


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--scale", type=int, default=100)
    ap.add_argument("--samples", type=int, default=32)
    ap.add_argument("--engine", default="eevee")
    ap.add_argument("--out", default=str(ROOT / "build/frames/3d"))
    ap.add_argument("--only", type=int, nargs=2)
    a = ap.parse_args()

    tl = json.loads((ROOT / "build/timeline.json").read_text("utf-8"))
    ranges = [(s["f0"], s["f1"]) for s in tl["shots"] if s["render"] in ("3d", "mix")]
    if a.only:
        ranges = [(max(a.only[0], x), min(a.only[1], y)) for x, y in ranges if x < a.only[1] and y > a.only[0]]
    out = Path(a.out)
    todo = [f for x, y in ranges for f in range(x, y) if not (out / f"{f:05d}.png").exists()]
    print(f"3D 镜头 {len(ranges)} 段，共 {sum(y - x for x, y in ranges)} 帧，待渲染 {len(todo)} 帧")
    if a.list:
        for x, y in ranges:
            print(f"  {x}–{y - 1}")
        return 0
    for i in range(0, len(todo), SEG):
        chunk = todo[i:i + SEG]
        cmd = [BLENDER, "-b", "-P", str(ROOT / "blender/render_segment.py"), "--",
               "--frames", *map(str, chunk), "--scale", str(a.scale), "--samples", str(a.samples),
               "--engine", a.engine, "--out", str(out)]
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=420)
        except subprocess.TimeoutExpired:
            print(f"{chunk[0]}–{chunk[-1]} 超时，已杀掉 Blender，下一轮重试")
            continue
        rendered = [(out / f"{f:05d}.png").exists() for f in chunk]
        n_ok = sum(rendered)
        status = "ok" if r.returncode == 0 or n_ok > 0 else "失败"
        print(f"[{i + len(chunk)}/{len(todo)}] {chunk[0]}–{chunk[-1]} {status} ({n_ok}/{len(chunk)})")
        if r.returncode and n_ok == 0:
            print(r.stdout[-1500:], r.stderr[-800:])
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
