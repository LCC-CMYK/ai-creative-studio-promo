"""逐帧渲染小方 3D 画面。每次运行新开 Blender 进程，已有的非空 PNG 直接跳过（断点续渲）。

  blender -b -P blender/render_segment.py -- --start 0 --end 24 [--scale 50] [--engine cycles] [--samples 24] [--out DIR]
  blender -b -P blender/render_segment.py -- --frames 100 450 1200     指定帧
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy

from cfg import *
from rig import Mascot
from sets import World, place_camera

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--start", type=int, default=0)
ap.add_argument("--end", type=int, default=0)
ap.add_argument("--frames", type=int, nargs="*")
ap.add_argument("--scale", type=int, default=100)
ap.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
ap.add_argument("--samples", type=int, default=32)
ap.add_argument("--out", default=str(OUT_DIR))
a = ap.parse_args(argv)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 1920, 1080
sc.render.resolution_percentage = a.scale
sc.render.fps = FPS
sc.render.image_settings.file_format = "PNG"
sc.render.image_settings.color_mode = "RGB"
if a.engine == "cycles":
    sc.render.engine = "CYCLES"
    sc.cycles.samples = a.samples
    sc.cycles.use_denoising = False
    sc.cycles.device = "CPU"
else:
    sc.render.engine = "BLENDER_EEVEE"
    try:
        sc.eevee.taa_render_samples = a.samples
        sc.eevee.use_gtao = False
        sc.eevee.use_bloom = False
        sc.eevee.use_ssr = False
        sc.eevee.use_shadows = False
    except AttributeError:
        try:
            sc.eevee.shadow_cube_size = "512"
        except Exception:
            pass
sc.world = bpy.data.worlds.new("w")
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
cam.data.sensor_width = 36
sc.collection.objects.link(cam)
sc.camera = cam

world = World()
mascot = Mascot()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)


def ui_path(app, t):
    """t 时刻 app 的界面帧路径；没渲染过的返回 None。"""
    rows = [r for r in TL["ui"] if r["app"] == app and r["start"] - 1e-9 <= t < r["end"] - 1e-9]
    if not rows:
        return None
    f = UI_DIR / app / f"{int(t * FPS + 1e-6):05d}.png"
    return f if f.exists() else None


def bind_ui(which, t):
    for (sp, key) in list(world.screens):
        if sp != which:
            continue
        world.set_image((sp, key), None)
    if which == "desk":
        if 146.25 - 1e-9 <= t < 155.156:
            world.set_image(("desk", "wps"), ui_path("wps", t))
        elif t >= 155.156:
            pass
        else:
            world.set_image(("desk", "claude"), ui_path("claude", t))
    elif which == "page":
        world.set_image(("studio", "wps"), ui_path("wps", t))
    else:
        for app in ("claude", "chatgpt", "photoshop", "jimeng", "jianying"):
            world.set_image(("studio", app), ui_path(app, t))
        world.set_image(("studio", "wps"), ui_path("wps", t))


def render_frame(f):
    p = out / f"{f:05d}.png"
    if p.exists() and p.stat().st_size > 0:
        return "skip"
    t = f / FPS
    which = scene_of(t)
    if not place_camera(cam, t):
        return "nocam"
    world.set_scene(which, t)
    bind_ui(which, t)
    mascot.apply(f)
    sc.render.filepath = str(p)
    bpy.ops.render.render(write_still=True)
    return "ok"


frames = a.frames if a.frames else range(a.start, a.end + 1)
n = {}
for f in frames:
    r = render_frame(f)
    n[r] = n.get(r, 0) + 1
print("SEGMENT", a.start, a.end, n)
