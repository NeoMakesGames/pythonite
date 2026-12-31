"""Makes models/crystal_golem.bbmodel of the "Crystal Boss" template: a normal Blockbench project that you can open and change there."""
import base64
import io
import json
import math
import random
import sys
import uuid

from PIL import Image

R = random.Random(8)
W = 128
sheet = Image.new("RGBA", (W, W), (0, 0, 0, 0))
shelf = [0, 0, 0]       # x, y, height of the row
elements, groups, by_name = [], [], {}
uid = lambda name: str(uuid.uuid5(uuid.NAMESPACE_URL, "pythonite/golem/" + name))
STONE = [(43, 40, 58), (54, 50, 72), (66, 62, 88), (82, 78, 108)]
GLOW = [(60, 190, 255), (130, 232, 255), (225, 252, 255)]
CRYSTAL = [(58, 60, 190), (92, 98, 240), (120, 170, 255), (190, 236, 255)]


def room(w, h):
    if shelf[0] + w > W:
        shelf[:] = [0, shelf[1] + shelf[2], 0]
    x, y = shelf[0], shelf[1]
    assert y + h <= W, "the picture is full"
    shelf[0] += w
    shelf[2] = max(shelf[2], h)
    return x, y


def paint(kind, x0, y0, w, h, side):
    big = [[R.random() for _ in range(w // 3 + 2)] for _ in range(h // 3 + 2)]
    veins = [(R.random() * w, R.random() * h, R.random() * math.tau) for _ in range(max(1, w * h // 90))]
    for y in range(h):
        for x in range(w):
            edge = x in (0, w - 1) or y in (0, h - 1)
            if kind == "stone":
                v = big[y // 3][x // 3] * .6 + R.random() * .4
                c = STONE[0 if v < .3 else 1 if v < .55 else 2 if v < .82 else 3]
                if side == "up":
                    c = tuple(min(255, k + 14) for k in c)
                if edge:
                    c = tuple(int(k * .78) for k in c)
                for vx, vy, a in veins:
                    d = abs((x - vx) * math.sin(a) - (y - vy) * math.cos(a) + math.sin((x + y) * .9) * .6)
                    if d < .55 and math.hypot(x - vx, y - vy) < 4.5:
                        c = GLOW[0] if d > .3 else GLOW[1]
            elif kind == "crystal":
                v = (x / max(1, w - 1) + (1 - y / max(1, h - 1)) * 1.6) / 2.6
                c = CRYSTAL[min(3, int(v * 4 + R.random() * .5))]
                if x == 0 or abs(x - w * .35) < .5:
                    c = CRYSTAL[3]
            else:       # glow
                r = math.hypot(x - (w - 1) / 2, y - (h - 1) / 2) / max(1, max(w, h) / 2)
                c = GLOW[2 if r < .45 else 1 if r < .8 else 0]
            sheet.putpixel((x0 + x, y0 + y), (*c, 255))


def cube(name, at, size, kind="stone", turn=(0, 0, 0), pivot=None, face=None):
    x, y, z = at
    w, h, d = size
    faces = {}
    for side, (fw, fh) in {"north": (w, h), "south": (w, h), "east": (d, h), "west": (d, h), "up": (w, d), "down": (w, d)}.items():
        u, v = room(math.ceil(fw), math.ceil(fh))
        paint(kind, u, v, math.ceil(fw), math.ceil(fh), side)
        if face and side == "north":
            face(u, v)
        faces[side] = {"uv": [u, v, u + fw, v + fh], "texture": 0}
    e = {"name": name, "box_uv": False, "from": [x, y, z], "to": [x + w, y + h, z + d], "autouv": 0, "color": len(elements) % 8, "origin": list(pivot or (x + w / 2, y + h / 2, z + d / 2)),
         "rotation": list(turn), "faces": faces, "type": "cube", "uuid": uid("cube " + name)}
    elements.append(e)
    return e["uuid"]


def bone(name, pivot, *children, turn=(0, 0, 0)):
    g = {"name": name, "origin": list(pivot), "rotation": list(turn), "color": 0, "uuid": uid("bone " + name), "export": True, "mirror_uv": False, "isOpen": True, "locked": False, "visibility": True, "autouv": 0}
    groups.append(g)
    by_name[name] = g["uuid"]
    return {"uuid": g["uuid"], "isOpen": True, "children": list(children)}


def eyes(u, v):
    for x, y in ((1, 4), (2, 4), (3, 5), (8, 4), (7, 4), (6, 5)):
        sheet.putpixel((u + x, v + y), (*GLOW[2], 255))
    for x in range(2, 8):
        sheet.putpixel((u + x, v + 7), (*STONE[0], 255))


def arm(side):
    s = 1 if side == "left" else -1
    x = 11 if s > 0 else -18
    return bone(f"arm_{side}", (s * 12, 35, 0),
                cube(f"shoulder_{side}", (x - .5, 30, -4.5), (8, 9, 9)), cube(f"arm_{side}", (x + 1, 17, -3), (5, 13, 6)),
                cube(f"fist_{side}", (x - 1, 7, -5), (9, 10, 10)),
                cube(f"spike_{side}", (x + 2, 38, -1.5), (3, 9, 3), "crystal", (0, 20, -18 * s)))


def leg(side):
    s = 1 if side == "left" else -1
    x = 2 if s > 0 else -9
    return bone(f"leg_{side}", (s * 5.5, 15, 0), cube(f"thigh_{side}", (x + .5, 7, -3), (6, 9, 6)), cube(f"foot_{side}", (x, 0, -5), (7, 7, 9)))


tree = [bone("golem", (0, 0, 0),
             bone("body", (0, 16, 0),
                  cube("hips", (-7, 15, -4), (14, 6, 8)), cube("chest", (-11, 21, -6), (22, 17, 12)), cube("core", (-3, 27, -7), (6, 6, 2), "glow", (0, 0, 45)),
                  bone("head", (0, 38, -2), cube("head", (-5, 37, -7), (10, 9, 9), face=eyes), cube("horn_left", (3, 45, -3), (2, 6, 2), "crystal", (0, 0, -20)), cube("horn_right", (-5, 45, -3), (2, 6, 2), "crystal", (0, 0, 20))),
                  arm("left"), arm("right"),
                  bone("crystals", (0, 34, 6), cube("crystal_a", (-2, 32, 4), (4, 15, 4), "crystal", (28, 0, 0)), cube("crystal_b", (4, 31, 4), (3, 11, 3), "crystal", (30, 0, -26)),
                       cube("crystal_c", (-7, 31, 4), (3, 12, 3), "crystal", (30, 0, 26)), cube("crystal_d", (-1.5, 24, 5), (3, 9, 3), "crystal", (55, 0, 0)))),
             leg("left"), leg("right"))]


def move(name, length, loop, **bones):
    """bone={"rotation": {seconds: (x, y, z)}, "position": ...}"""
    animators = {}
    for b, channels in bones.items():
        keys = []
        for channel, frames in channels.items():
            for t, v in frames.items():
                keys.append({"channel": channel, "data_points": [dict(zip("xyz", map(str, v)))], "uuid": uid(f"{name} {b} {channel} {t}"), "time": t, "color": -1, "interpolation": "catmullrom" if loop == "loop" else "linear"})
        animators[by_name[b]] = {"name": b, "type": "bone", "rotation_global": False, "quaternion_interpolation": False, "keyframes": keys}
    return {"uuid": uid("animation " + name), "name": name, "loop": loop, "override": False, "length": length, "snapping": 20, "selected": False, "anim_time_update": "", "blend_weight": "", "start_delay": "", "loop_delay": "", "animators": animators}


rot = lambda **k: {"rotation": {float(t[1:].replace("_", ".")): v for t, v in k.items()}}
swing = lambda a: {"rotation": {0.0: (a, 0, 0), 0.5: (-a, 0, 0), 1.0: (a, 0, 0)}}
animations = [
    move("idle", 3, "loop", body={"position": {0.0: (0, 0, 0), 1.5: (0, -.6, 0), 3.0: (0, 0, 0)}}, arm_left={"rotation": {0.0: (0, 0, 3), 1.5: (4, 0, 6), 3.0: (0, 0, 3)}},
         arm_right={"rotation": {0.0: (0, 0, -3), 1.5: (4, 0, -6), 3.0: (0, 0, -3)}}, crystals={"position": {0.0: (0, 0, 0), 1.5: ("0", "math.sin(query.anim_time * 120) * 0.4", "0"), 3.0: (0, 0, 0)}}),
    move("walk", 1, "loop", leg_left=swing(34), leg_right=swing(-34), arm_left=swing(-26), arm_right=swing(26),
         body={"rotation": {0.0: (-4, 0, 3), 0.5: (-4, 0, -3), 1.0: (-4, 0, 3)}, "position": {0.0: (0, -.8, 0), 0.25: (0, .6, 0), 0.5: (0, -.8, 0), 0.75: (0, .6, 0), 1.0: (0, -.8, 0)}}),
    move("attack", .6, "once", arm_right=rot(t0=(0, 0, 0), t0_15=(-45, 0, -15), t0_3=(115, 20, 0), t0_4=(100, 15, 0), t0_6=(0, 0, 0)), body=rot(t0=(0, 0, 0), t0_15=(4, -20, 0), t0_3=(-12, 25, 0), t0_6=(0, 0, 0))),
    move("slam", 1.5, "once", arm_left=rot(t0=(0, 0, 0), t0_6=(185, 0, 14), t0_85=(190, 0, 10), t0_95=(42, 0, 0), t1_2=(42, 0, 0), t1_5=(0, 0, 0)), arm_right=rot(t0=(0, 0, 0), t0_6=(185, 0, -14), t0_85=(190, 0, -10), t0_95=(42, 0, 0), t1_2=(42, 0, 0), t1_5=(0, 0, 0)),
         body=rot(t0=(0, 0, 0), t0_6=(14, 0, 0), t0_85=(16, 0, 0), t0_95=(-48, 0, 0), t1_2=(-46, 0, 0), t1_5=(0, 0, 0)), head=rot(t0=(0, 0, 0), t0_6=(20, 0, 0), t0_95=(30, 0, 0), t1_5=(0, 0, 0))),
    move("roar", 1.4, "once", body=rot(t0=(0, 0, 0), t0_3=(12, 0, 0), t1_1=(12, 0, 0), t1_4=(0, 0, 0)), head=rot(t0=(0, 0, 0), t0_3=(38, 0, 0), t0_5=(38, 8, 0), t0_7=(38, -8, 0), t0_9=(38, 8, 0), t1_1=(36, 0, 0), t1_4=(0, 0, 0)),
         arm_left=rot(t0=(0, 0, 0), t0_3=(-20, 0, 55), t1_1=(-20, 0, 60), t1_4=(0, 0, 0)), arm_right=rot(t0=(0, 0, 0), t0_3=(-20, 0, -55), t1_1=(-20, 0, -60), t1_4=(0, 0, 0))),
    move("death", 1, "hold", golem={"rotation": {0.0: (0, 0, 0), .4: (0, 0, 0), .9: (-84, 0, 0), 1.0: (-80, 0, 0)}, "position": {0.0: (0, 0, 0), .9: (0, 5, 0)}}, body=rot(t0=(0, 0, 0), t0_3=(-25, 0, 6), t0_9=(-6, 0, 0)), head=rot(t0=(0, 0, 0), t0_3=(-30, 0, 10)),
         arm_left=rot(t0=(0, 0, 0), t0_9=(30, 0, 40)), arm_right=rot(t0=(0, 0, 0), t0_9=(20, 0, -50))),
]
data = io.BytesIO()
sheet.save(data, "PNG")
project = {
    "meta": {"format_version": "5.0", "model_format": "free", "box_uv": False}, "name": "crystal_golem", "model_identifier": "", "visible_box": [1, 1, 0], "variable_placeholders": "", "variable_placeholder_buttons": [],
    "timeline_setups": [], "unhandled_root_fields": {}, "resolution": {"width": W, "height": W}, "elements": elements, "groups": groups, "outliner": tree,
    "textures": [{"path": "", "name": "crystal_golem.png", "folder": "", "namespace": "", "id": "0", "width": W, "height": W, "uv_width": W, "uv_height": W, "particle": False, "render_mode": "default", "render_sides": "auto", "frame_time": 1,
                  "frame_order_type": "loop", "visible": True, "internal": True, "saved": True, "uuid": uid("texture"), "source": "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()}],
    "animations": animations,
}
open(sys.argv[1], "w", encoding="utf-8").write(json.dumps(project))
print(len(elements), "cubes", shelf)
