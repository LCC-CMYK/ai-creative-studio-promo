"""小方：体素模型 + 把 mascot.json 的一行通道值落到骨架上。
局部坐标：正面朝 -y，x 右，z 上，脚底在 z=0。身高 1.3（腿 0.3 + 身体 1.0）。
"""
import bpy
import math
from mathutils import Euler, Quaternion, Vector

from cfg import *

_CUBE = None


def unit_cube():
    global _CUBE
    if _CUBE is None:
        bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        _CUBE = o.data
        bpy.data.objects.remove(o)
    return _CUBE


def mat(name, color, rough=0.6, emit=0.0, image=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    if image:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(str(image), check_existing=True)
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    if emit:
        b.inputs["Emission Color"].default_value = color
        b.inputs["Emission Strength"].default_value = emit
    return m


def empty(name, parent=None, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location = loc
    o.rotation_mode = "XYZ"
    return o


def box(name, size, loc, material, parent):
    o = bpy.data.objects.new(name, unit_cube().copy())
    bpy.context.scene.collection.objects.link(o)
    o.scale, o.location, o.parent = size, loc, parent
    o.data.materials.clear()
    o.data.materials.append(material)
    return o


ITEMS = {   # 物品：(尺寸, 颜色, 贴图)
    "task_card": ((0.95, 0.05, 0.62), "blue", None), "reply_strip": ((1.8, 0.04, 0.4), "black", None),
    "mv_image": ((1.0, 0.04, 0.6), "white", "p04_144d4d84.jpg"), "image": ((0.8, 0.04, 0.5), "white", "p04_144d4d84.jpg"),
    "thumbnail": ((0.6, 0.04, 0.6), "white", "p26_6d7719f7.png"), "playhead": ((0.06, 0.06, 1.3), "blue", None),
}


class Mascot:
    def __init__(self):
        orange, black, white = mat("orange", COL["orange"]), mat("face", COL["black"], 0.4), mat("eye", COL["white"], 0.5, 0.5)
        self.root = empty("mascot")
        self.tilt = empty("tilt", self.root)
        self.sq = empty("squash", self.tilt)
        box("body", (1, 1, 1), (0, 0, 0.8), orange, self.sq)
        box("face", (0.74, 0.04, 0.56), (0, -0.51, 0.9), black, self.sq)
        self.legs, self.arms, self.eyes = [], [], []
        for s in (-1, 1):
            p = empty("leg", self.sq, (0.25 * s, 0, 0.3))
            box("leg_box", (0.3, 0.3, 0.3), (0, 0, -0.15), orange, p)
            self.legs.append(p)
            p = empty("arm", self.sq, (0.62 * s, 0, 1.0))
            box("arm_box", (0.24, 0.24, 0.5), (0, 0, -0.25), orange, p)
            self.arms.append(p)
            e = empty("eye", self.sq, (0.17 * s, -0.54, 0.9))
            sq_ = box("e_sq", (0.14, 0.03, 0.16), (0, 0, 0), white, e)
            ch = [box("e_ch", (0.12, 0.03, 0.04), (0.04 * k, 0, 0.0), white, e) for k in (-1, 1)]
            for c, k in zip(ch, (-1, 1)):
                c.rotation_euler = (0, math.radians(35) * k, 0)
            self.eyes.append((e, sq_, ch))
        self.mats = {"orange": orange, "black": mat("i_black", COL["black"]), "blue": mat("i_blue", COL["blue"]),
                     "white": mat("i_white", COL["white"])}
        self.items = {}
        for n, (size, col, tex) in ITEMS.items():
            m = mat("item_" + n, COL[col], image=UI_DIR.parent.parent.parent / "assets/ppt" / tex) if tex else self.mats[col]
            self.items[n] = box("item_" + n, size, (0, -0.85, 0.95), m, self.tilt)
            self.items[n].hide_render = True

    def hide(self):
        self.root.hide_render = True
        for o in self.root.children_recursive:
            o.hide_render = True

    def _show(self, hold):
        self.root.hide_render = False
        for o in self.root.children_recursive:
            o.hide_render = False
        for n, o in self.items.items():
            o.hide_render = n != hold

    def face_angle(self, space, name, pos, travel):
        """朝向：camera / away / side 是相对镜头的方向，其余是锚点名（朝它转 40%，行进时 80%，保持半侧脸对镜头）。"""
        if name in (None, "camera"):
            return 0.0
        if name == "away":
            return math.pi
        if name == "side":
            return math.pi / 2
        g = anchor_gaze(space, name)
        if g is None:
            return 0.0
        dx, dy = g[0] - pos[0], g[1] - pos[1]
        if abs(dx) < 0.3:
            dx = -0.3 if pos[0] > 0 else 0.3
        return math.atan2(dx, -dy) * (0.8 if travel else 0.4)

    def apply(self, f):
        d = dict(zip(ROW, MS["frames"][f]))
        seg = SEGS[d["seg"]]
        sp, i = seg["space"], seg["i"]
        a, b = anchor_pos(sp, seg["anchor_from"], i), anchor_pos(sp, seg["anchor_to"], i)
        if not d["vis"] or a is None or b is None:
            self.hide()
            return False
        self._show(d["hold"])
        travel = seg["anchor_from"] != seg["anchor_to"]
        p = lerp3(a, b, d["u"])
        psi = angle_lerp(self.face_angle(sp, seg["face_from"], p, travel), self.face_angle(sp, seg["face_to"], p, travel), d["fw"])
        k = SPACE_K.get(sp, 1.0)
        self.root.location = (p[0] + d["x"] * k, p[1] + d["y"] * k, p[2] + d["z"] * k)
        self.root.rotation_euler = (0, 0, psi + math.radians(d["yaw"]))
        self.root.scale = (d["s"] * k,) * 3
        self.tilt.rotation_euler = (math.radians(d["pitch"]), math.radians(d["roll"]), 0)
        h = 1 / math.sqrt(max(d["sq"], 0.2))
        self.sq.scale = (h, h, d["sq"])
        sit = d["pose"] in ("sit", "hug_knees")
        for leg, ang in zip(self.legs, (d["leg_l"], d["leg_r"])):
            leg.rotation_euler = (math.radians(-90 - ang if sit else -ang), 0, 0)
        for k, (arm, ang) in enumerate(zip(self.arms, (d["arm_l"], d["arm_r"]))):
            side = -1 if k == 0 else 1
            ph = math.radians(35 + 35 * min(1, max(0, (ang - 30) / 60)))
            a_ = math.radians(ang)
            hz = Vector((side * math.cos(ph), -math.sin(ph), 0))
            v = hz * math.sin(a_) + Vector((0, 0, -math.cos(a_)))
            arm.rotation_mode = "QUATERNION"
            arm.rotation_quaternion = Vector((0, 0, -1)).rotation_difference(v)
        shape = d["eye_shape"]
        for e, sq_, ch in self.eyes:
            e.location.x = math.copysign(0.17, e.location.x) + d["eye_dx"] * 0.12
            e.location.z = 0.9 + d["eye_dy"] * 0.1
            sq_.hide_render = shape == "happy"
            for c in ch:
                c.hide_render = shape != "happy"
            w, hh = {"square": (0.14, 0.16), "wide": (0.2, 0.24), "line": (0.2, 0.05)}.get(shape, (0.14, 0.16))
            sq_.scale = (w, 0.03, hh * max(d["eye"], 0.08))
        return True
