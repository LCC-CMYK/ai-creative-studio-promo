"""场景布置：书桌、工作室、灯光、屏幕贴图、镜头。"""
import bpy
import math
from mathutils import Vector

from cfg import *
from rig import box, empty, mat


def _coll(name):
    c = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(c)
    return c


def _move(obj, coll):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    coll.objects.link(obj)


def _screen_mat(name):
    """自发光屏幕材质；贴图用 Closest，推到屏幕上时能看到像素块。"""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.interpolation = "Closest"
    tex.extension = "EXTEND"
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    em.inputs["Strength"].default_value = 1.0
    return m, tex


def plane(name, w, h, loc, material, parent=None):
    bpy.ops.mesh.primitive_plane_add(size=1)
    o = bpy.context.object
    o.name = name
    o.scale = (w, h, 1)
    o.rotation_euler = (math.pi / 2, 0, 0)     # 法线朝 -y（朝镜头）
    o.location = loc
    o.data.materials.append(material)
    o.parent = parent
    return o


class World:
    def __init__(self):
        sc = bpy.context.scene
        self.desk, self.studio = _coll("desk"), _coll("studio")
        self.screens = {}          # key → (object, texture node)
        self._build_desk()
        self._build_studio()
        sc.view_settings.view_transform = "Standard"
        sc.view_settings.look = "None"

    # ── 书桌 ──
    def _build_desk(self):
        dark, black = mat("d_desk", lin("#3A3A3A"), 0.8), mat("d_black", COL["black"], 0.5)
        key_m, key_b = mat("d_key", COL["light"], 0.5), mat("d_keybase", lin("#1A1A1A"), 0.6)
        objs = []
        root = empty("desk_root")
        objs.append(root)
        objs.append(box("desk_top", (70, 40, 1.0), (0, -10, -0.5), dark, root))
        objs.append(box("bezel", (16.8, 0.7, 10.8), (0, 0.3, 9.5), black, root))
        objs.append(box("neck", (1.4, 0.9, 4.6), (0, 0.9, 2.3), black, root))
        objs.append(box("base", (6.2, 3.6, 0.25), (0, -1.0, 0.125), black, root))
        objs.append(box("kb_base", (12.4, 4.4, 0.2), (0, -6.8, 0.1), key_b, root))
        for r in range(6):
            for c in range(17):
                objs.append(box("key", (0.62, 0.62, 0.35), (-5.6 + c * 0.7, -8.0 + r * 0.7, 0.375), key_m, root))
        # 屏幕：16:10 的 Claude / 监视器贴图，16:9 的 WPS 结束页
        for key, w, h in (("claude", 16, 10), ("wps", 16, 9)):
            m, tex = _screen_mat("scr_" + key)
            o = plane("screen_" + key, w, h, (0, -0.06, 9.5), m, root)
            objs.append(o)
            self.screens[("desk", key)] = (o, tex)
        # 台灯：灯头 + 灯光
        lamp = empty("lamp", root, (9.5, -2.0, 0.0))
        objs += [lamp, box("lamp_base", (2.6, 2.6, 0.3), (0, 0, 0.15), black, lamp),
                 box("lamp_arm", (0.25, 0.25, 6.5), (0, 0, 3.4), black, lamp)]
        head = box("lamp_head", (2.2, 1.0, 0.7), (-0.8, 0, 6.8), mat("d_lamp", COL["white"], 0.4), lamp)
        objs.append(head)
        self.lamp_light = bpy.data.objects.new("lamp_light", bpy.data.lights.new("lamp_light", "SPOT"))
        bpy.context.scene.collection.objects.link(self.lamp_light)
        self.lamp_light.data.spot_size = math.radians(80)
        self.lamp_light.data.spot_blend = 0.6
        self.lamp_light.data.energy = 900
        self.lamp_light.location = (8.7, -2.0, 6.6)
        self.lamp_light.rotation_euler = (math.radians(15), math.radians(-25), 0)
        objs.append(self.lamp_light)
        # 环境：极暗，只靠屏幕光和一盏很弱的轮廓光
        rim = bpy.data.objects.new("desk_rim", bpy.data.lights.new("desk_rim", "AREA"))
        bpy.context.scene.collection.objects.link(rim)
        rim.data.energy, rim.data.size = 2200, 24
        rim.location, rim.rotation_euler = (0, -22, 20), (math.radians(60), 0, 0)
        objs.append(rim)
        self.scr_light = bpy.data.objects.new("scr_light", bpy.data.lights.new("scr_light", "AREA"))
        bpy.context.scene.collection.objects.link(self.scr_light)
        self.scr_light.data.size, self.scr_light.data.size_y = 15, 9
        self.scr_light.location, self.scr_light.rotation_euler = (0, -0.25, 9.5), (math.radians(-90), 0, 0)
        objs.append(self.scr_light)
        for o in objs:
            _move(o, self.desk)

    # ── 工作室 ──
    def _build_studio(self):
        white, black = mat("s_floor", COL["floor"], 0.9), mat("s_black", COL["black"], 0.5)
        root = empty("studio_root")
        objs = [root, box("floor", (400, 200, 1), (0, 0, -0.5), white, root)]
        for app, x in WIN_X.items():
            w, h, k = WIN_PX.get(app, (1280, 800, PX))
            ww, hh = w * k, h * k
            objs.append(box("frame_" + app, (ww + 0.5, 0.3, hh + 0.5), (x, SY + 0.15, BOARD_Z0 + hh / 2), black, root))
            m, tex = _screen_mat("win_" + app)
            o = plane("win_" + app, ww, hh, (x, SY - 0.02, BOARD_Z0 + hh / 2), m, root)
            objs.append(o)
            self.screens[("studio", app)] = (o, tex)
            if app == "wps":
                self.wps_objs = [o, objs[-2]]
        sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
        bpy.context.scene.collection.objects.link(sun)
        sun.data.energy, sun.data.angle = 1.3, math.radians(12)
        sun.rotation_euler = (math.radians(50), 0, math.radians(-20))
        objs.append(sun)
        for o in objs:
            _move(o, self.studio)

    # ── 逐帧 ──
    def set_scene(self, which, t):
        """切换书桌 / 工作室，调整世界色与灯。"""
        for o in getattr(self, "wps_objs", []):
            o.hide_render = t < 37.969
        self.desk.hide_render = which not in ("desk",)
        self.studio.hide_render = which not in ("studio", "page", "concept")
        # 避免 Eevee probe bake crash：不用节点世界，直接设颜色
        w = bpy.context.scene.world
        w.use_nodes = False
        if which == "desk":
            w.color = (0.004, 0.004, 0.004)
            on = T_DESK_BACK <= t < 155.156
            self.scr_light.data.energy = 2600 if 1.875 <= t < 155.156 else 0
            self.lamp_light.hide_render = not on
        else:
            w.color = (0.9, 0.9, 0.9)

    def set_image(self, key, path):
        obj, tex = self.screens[key]
        if path is None:
            obj.hide_render = True
            return
        obj.hide_render = False
        img = bpy.data.images.load(str(path), check_existing=True)
        img.reload()
        tex.image = img


# ───────────────────────── 镜头 ─────────────────────────
# 每段：(起, 止, [(t, 位置, 目标, 焦距)...])，段内按 smoothstep 插值，段间硬切（不跨镜头）。
def _kf(*k):
    return list(k)


CAMS = [
    (0.0, 3.75, _kf((0.0, (0, -30, 8.2), (0, 0, 8.2), 35), (3.75, (0, -27, 8.4), (0, 0, 8.6), 35))),
    (3.75, 7.5, _kf((3.75, (0, -27, 8.4), (0, 0, 8.6), 35), (7.5, (0, -22.2, 9.4), (0, 0, 9.5), 35))),
    (7.5, 11.25, _kf((7.5, (0, -16.4, 9.5), (0, 0, 9.5), 35))),
    (11.25, 13.125, _kf((11.25, (0, -16.4, 9.5), (0, 0, 9.5), 35), (12.2, (0, -36, 13), (0, -4, 4.0), 35),
                        (13.125, (0, -36, 13), (0, -4, 4.0), 35))),
    (13.125, 15.0, _kf((13.125, (0, -36, 13), (0, -4, 4.0), 35), (14.4, (0, -9, 8.0), (0, 0, 7.0), 35),
                       (15.0, (0, -1.25, 9.5), (0, 0, 9.5), 35))),
    # 工作室
    (15.0, 16.5, _kf((15.0, (0, SY - 75, 10), (0, SY, 5), 28), (16.5, (0, SY - 75, 10), (0, SY, 5), 28))),
    (16.5, 18.75, _kf((16.5, (0, SY - 75, 10), (0, SY, 5), 28), (18.75, (-29, SY - 38, 6.5), (-29, SY, 5), 35))),
    (18.75, 24.375, _kf((18.75, (-24, SY - 34, 6.0), (-22, SY, 5), 35), (24.375, (-17.6, SY - 26, 5.5), (-17.6, SY, 5.2), 35))),
    (24.375, 28.125, _kf((24.375, (0, SY - 20, 20), (0, SY, 5), 35), (28.125, (0, SY - 21, 21), (0, SY, 5), 35))),
    (28.125, 31.875, _kf((28.125, (15, SY - 30, 6), (17.6, SY, 5), 35), (31.875, (17.6, SY - 24, 5.5), (17.6, SY, 5), 35))),
    (31.875, 33.75, _kf((31.875, (17.6, SY - 24, 5.5), (17.6, SY, 5), 35), (32.5, (17.6, SY - 40, 9), (17.6, SY, 5), 35),
                        (33.75, (30, SY - 36, 7), (31, SY - 8, 3), 35))),
    (33.75, 37.5, _kf((33.75, (22, SY - 24, 4.5), (33, SY, 4), 35), (37.5, (36, SY - 26, 4.5), (41.5, SY, 4), 35))),
    (37.5, 39.375, _kf((37.5, (20, SY - 48, 12), (20, SY, 5), 28), (39.375, (22, SY - 55, 12), (22, SY, 5), 28))),
    # 书桌（结尾）
    (135.0, 136.2, _kf((135.0, (0, -1.25, 9.5), (0, 0, 9.5), 35), (136.2, (0, -36, 13), (0, -4, 4.0), 35))),
    (136.2, 140.625, _kf((136.2, (0, -36, 13), (0, -4, 4.0), 35), (140.625, (0, -22, 8.0), (-2, -4, 3.5), 35))),
    (140.625, 142.5, _kf((140.625, (-1, -13, 15), (-3, -6.8, 0.5), 40), (142.5, (-1, -13, 15), (-3, -6.8, 0.5), 40))),
    (142.5, 146.25, _kf((142.5, (0, -15, 7.2), (-1, -3, 6.5), 35), (146.25, (0, -15, 7.2), (-1, -3, 6.5), 35))),
    (146.25, 151.875, _kf((146.25, (0, -30, 6.4), (0, 0, 6.3), 35), (151.875, (0, -27, 6.4), (0, 0, 6.3), 35))),
    (151.875, 156.0, _kf((151.875, (0, -27, 6.4), (0, 0, 6.3), 35))),
]


def _ss(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def cam_at(t):
    for a, b, ks in CAMS:
        if a <= t < b:
            for i in range(len(ks) - 1):
                if ks[i][0] <= t <= ks[i + 1][0]:
                    u = _ss((t - ks[i][0]) / max(ks[i + 1][0] - ks[i][0], 1e-6))
                    return (lerp3(ks[i][1], ks[i + 1][1], u), lerp3(ks[i][2], ks[i + 1][2], u),
                            ks[i][3] + (ks[i + 1][3] - ks[i][3]) * u)
            k = ks[-1]
            return k[1], k[2], k[3]
    return None


def place_camera(cam, t):
    # page/concept 镜头：用 mascot 当前 space 决定
    from cfg import MS, ROW, SEGS, PAGE_CAM
    f = int(t * 30 + 1e-6)
    if 0 <= f < len(MS["frames"]):
        d = MS["frames"][f]
        sp = SEGS[d[ROW.index("seg")]]["space"] if d else None
        if sp in ("page", "concept"):
            loc, tgt, lens = PAGE_CAM
            cam.location = loc
            dv = Vector(tgt) - Vector(loc)
            cam.rotation_euler = dv.to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            return True
    c = cam_at(t)
    if c is None:
        return False
    loc, tgt, lens = c
    cam.location = loc
    d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    return True
