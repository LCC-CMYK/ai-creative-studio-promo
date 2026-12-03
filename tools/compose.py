"""合成最终 MP4。

逻辑：
  1. 按 timeline.json 的 shots 顺序，逐镜头生成一段视频。
     - render == "3d"  → 从 build/frames/3d/ 取 PNG 序列
     - render == "mix" → 从 build/frames/ui/wps/ 取 WPS 页面 PNG 序列
  2. clips 轨道：在指定帧范围内把原片切片叠加到 WPS 窗口区域（frame_pct 宽度，居中）。
     duotone_until 以内先做双色调（蓝/白），之后恢复原色（ffmpeg colorchannelmixer）。
  3. 所有段拼接成 build/final.mp4（无音频，音频留给后续阶段）。

用法：
  python tools/compose.py --list          列出各段
  python tools/compose.py --only 0 450    只合成帧 0–449
  python tools/compose.py                 全片
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
CLIPS_SRC = Path(r"D:\ai创意")   # 原片目录（只读）
FPS = 30
W, H = 1920, 1080


def run(cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode:
        print("ffmpeg 失败:", r.stderr[-800:])
        sys.exit(1)
    return r


def frame_seq(directory, f0, f1, fps=FPS):
    """PNG 序列 → ffmpeg input args (concat demuxer list file)."""
    lst = BUILD / "_bl" / f"seg_{f0}_{f1}.txt"
    lst.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for f in range(f0, f1):
        p = Path(directory) / f"{f:05d}.png"
        if not p.exists():
            p = Path(directory) / f"{f0:05d}.png"   # fallback: first frame
        lines.append(f"file '{p.as_posix()}'\nduration {1/fps:.6f}")
    # concat demuxer drops the duration of the final entry, so repeat it
    lines.append(f"file '{p.as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    return ["-f", "concat", "-safe", "0", "-i", str(lst)]


def clip_filter(clip, f0, f1):
    """把原片片段以 duotone 或原色叠加到 WPS 窗口区域（frame_pct 居中）."""
    src = CLIPS_SRC / clip["src"]
    if not src.exists():
        return None, None
    pct = clip.get("frame_pct", 70) / 100
    cw = int(W * pct / 2) * 2        # 偶数
    ch = int(cw * 9 / 16 / 2) * 2
    cx = (W - cw) // 2
    cy = (H - ch) // 2
    t_in = clip["in"]
    dt_until = clip.get("duotone_until")
    # 相对帧范围内 duotone 切换时刻
    dt_f = int(dt_until * FPS) if dt_until else None
    return src, (cw, ch, cx, cy, t_in, dt_f, f0, f1)


def build_segment(shot, tl_clips, out_path):
    f0, f1, render = shot["f0"], shot["f1"], shot["render"]
    if out_path.exists() and out_path.stat().st_size > 0:
        return "skip"

    # 3d 与 mix 都取 Blender 帧（mix 镜头已把 WPS 页面贴在展板上并带小方）
    seq_dir = BUILD / "frames" / "3d"

    # 检查该段是否有原片叠加
    seg_clips = [c for c in tl_clips if c["f_at"] < f1 and c["f_end"] > f0]

    if not seg_clips:
        # 纯序列 → 直接编码
        inp = frame_seq(seq_dir, f0, f1)
        cmd = ["ffmpeg", "-loglevel", "error", "-y",
               *inp,
               "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black",
               "-r", str(FPS), "-c:v", "libx264", "-preset", "fast",
               "-pix_fmt", "yuv420p", str(out_path)]
        run(cmd)
        return "ok"

    # 有原片叠加：先出底层序列，再 overlay
    base_path = BUILD / "_bl" / f"base_{f0}_{f1}.mp4"
    inp = frame_seq(seq_dir, f0, f1)
    cmd = ["ffmpeg", "-loglevel", "error", "-y",
           *inp,
           "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black",
           "-r", str(FPS), "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", str(base_path)]
    run(cmd)

    result = str(base_path)
    for clip in seg_clips:
        src = CLIPS_SRC / clip["src"]
        if not src.exists():
            print(f"  跳过缺失原片: {clip['src']}")
            continue
        pct = clip.get("frame_pct", 70) / 100
        cw = int(W * pct / 2) * 2
        ch = int(cw * 9 / 16 / 2) * 2
        cx = (W - cw) // 2
        cy = (H - ch) // 2
        cf0 = max(clip["f_at"], f0)
        cf1 = min(clip["f_end"], f1)
        t_offset = clip["in"] + (cf0 - clip["f_at"]) / FPS
        dur = (cf1 - cf0) / FPS
        dt_until = clip.get("duotone_until")

        if dt_until:
            dt_f_rel = int((dt_until - cf0 / FPS) * FPS)
            vf = (f"scale={cw}:{ch},"
                  f"colorchannelmixer=enable='lt(n,{dt_f_rel})':"
                  f"rr=0:rg=0.106:rb=0.894:gg=0:gb=0:bb=0:gr=0:br=0")
        else:
            vf = f"scale={cw}:{ch}"

        overlay_path = BUILD / "_bl" / f"ov_{clip['id']}_{f0}.mp4"
        cmd2 = ["ffmpeg", "-loglevel", "error", "-y",
                "-ss", str(t_offset), "-t", str(dur), "-i", str(src),
                "-vf", vf, "-r", str(FPS), "-c:v", "libx264", "-preset", "fast",
                "-pix_fmt", "yuv420p", str(overlay_path)]
        run(cmd2)

        merged = BUILD / "_bl" / f"merged_{clip['id']}_{f0}.mp4"
        t_start = (cf0 - f0) / FPS
        cmd3 = ["ffmpeg", "-loglevel", "error", "-y",
                "-i", result, "-i", str(overlay_path),
                "-filter_complex", f"[0:v][1:v]overlay={cx}:{cy}:enable='gte(t,{t_start})'",
                "-c:v", "libx264", "-preset", "fast", "-pix_fmt", "yuv420p", str(merged)]
        run(cmd3)
        result = str(merged)

    # 最终 copy
    cmd4 = ["ffmpeg", "-loglevel", "error", "-y", "-i", result,
            "-c", "copy", str(out_path)]
    run(cmd4)
    return "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--only", type=int, nargs=2)
    a = ap.parse_args()

    tl = json.loads((BUILD / "timeline.json").read_text("utf-8"))
    shots = tl["shots"]
    clips = tl["clips"]
    if a.only:
        shots = [s for s in shots if s["f0"] < a.only[1] and s["f1"] > a.only[0]]

    out_dir = BUILD / "_bl" / "segs"
    out_dir.mkdir(parents=True, exist_ok=True)
    seg_files = []

    if a.list:
        for s in shots:
            print(f"  {s['id']} f{s['f0']}-{s['f1']} {s['render']}")
        return 0

    # 整段一次编码，避免 concat demuxer 每段多一帧
    n = shots[-1]["f1"]
    lst = BUILD / "_bl" / "all_frames.txt"
    seq = BUILD / "frames" / "3d"
    lines = []
    for f in range(n):
        lines.append(f"file '{(seq / f'{f:05d}.png').as_posix()}'\nduration {1/FPS:.6f}")
    lines.append(f"file '{(seq / f'{n-1:05d}.png').as_posix()}'")
    lst.write_text("\n".join(lines), encoding="utf-8")
    final = BUILD / "final_noaudio.mp4"
    cmd = ["ffmpeg", "-loglevel", "error", "-y",
           "-f", "concat", "-safe", "0", "-i", str(lst),
           "-vf", f"scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black",
           "-r", str(FPS), "-frames:v", str(n), "-c:v", "libx264", "-preset", "veryfast", "-threads", "2", "-x264-params", "rc-lookahead=10:ref=2",
           "-pix_fmt", "yuv420p", str(final)]
    run(cmd)
    print(f"合成完成: {final}  ({final.stat().st_size/1e6:.1f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
