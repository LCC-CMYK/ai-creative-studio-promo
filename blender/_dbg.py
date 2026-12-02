"""逐步诊断：先只建世界和摄像机，再逐渐加 World / Mascot / 渲染。"""
import bpy, sys
sys.path.insert(0, r"D:\ai创意\production\blender")
from cfg import *

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.resolution_x, sc.render.resolution_y = 960, 540
sc.render.engine = "BLENDER_EEVEE"
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = False
sc.world.color = (0.9, 0.9, 0.9)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam); sc.camera = cam
cam.location = (0, SY - 75, 10); cam.rotation_euler = (1.5708, 0, 0)

step = int(sys.argv[-1]) if sys.argv[-1].isdigit() else 0
print(f"DBG step={step}")

if step >= 1:
    from sets import World
    world = World()
    world.set_scene("studio", 16.0)
    print("DBG World ok")

if step >= 2:
    from rig import Mascot
    mascot = Mascot()
    mascot.apply(480)
    print("DBG Mascot ok")

if step >= 3:
    from sets import place_camera
    place_camera(cam, 16.0)
    sc.render.filepath = r"D:\ai创意\production\build\_bl\dbg_out.png"
    bpy.ops.render.render(write_still=True)
    print("DBG render ok")
