"""blender -b --factory-startup --python-exit-code 1 -P test_check_moving.py
Small scenes with the faults found in the rocket and wizard themes (2026-12), and with what must not be reported."""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_moving  # noqa: E402

FAILED = []


def ok(what, good):
    print("ok  " if good else "FAIL", what)
    if not good:
        FAILED.append(what)


def fresh():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, 60
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type, cam.data.ortho_scale, cam.location = "ORTHO", 4.0, (0, -10, 1)
    cam.rotation_euler = (1.5708, 0, 0)
    root = bpy.data.objects.new("island_root", None)
    for o in (cam, root):
        scene.collection.objects.link(o)
    scene.camera = cam
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    return root


def box(name, size, at, root):
    x, y, z = (v / 2 for v in size)
    v = [(i, j, k) for i in (-x, x) for j in (-y, y) for k in (-z, z)]
    f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(v, [], f)
    o = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.parent = at, root
    return o


def move(o, keys):
    for frame, at in keys:
        o.location = at
        o.keyframe_insert("location", frame=frame)
    for c in o.animation_data.action.fcurves:
        for k in c.keyframe_points:
            k.interpolation = "LINEAR"


def pairs(**kw):
    r = check_moving.check(**kw)
    return {f["pair"]: f for f in r["found"]}, r


# the fin: comes down through the hull's thick rim, and is sunk deeper than that into the hull where it rests
root = fresh()
box("hull", (.6, .6, 1.0), (0, 0, .5), root)
box("rim", (.8, .8, .1), (0, 0, 1.0), root)
move(box("fin", (.3, .1, .3), (0, 0, 0), root), [(1, (.4, 0, 1.9)), (40, (.4, 0, .4))])
found, _ = pairs()
ok("fin: the rim it passes is reported", ("fin", "rim") in found)
ok("fin: the hull it rests in does not hide it", found.get(("fin", "hull"), {}).get("rest", 0) > 0)
f = found.get(("fin", "rim"), {"first": 0, "last": 99, "worst": (0, 0, 0, (0, 0))})
ok(f"fin: only while it passes ({f['first']:g}-{f['last']:g})", 10 < f["first"] < f["last"] < 40)
ok(f"fin: points at the place {f['worst'][3]}", abs(f["worst"][3][0] - 676) < 60 and abs(f["worst"][3][1] - 960) < 60)

# the roof: a shape key swells out through the beam and back under it
root = fresh()
box("beam", (1, .1, .1), (0, 0, 1.0), root)
roof = box("roof", (.8, .8, .2), (0, 0, .5), root)
roof.shape_key_add(name="Basis")
big = roof.shape_key_add(name="big")
for p in big.data:
    p.co.z *= 6
for frame, value in ((1, 0), (30, 1), (60, 0)):
    big.value = value
    big.keyframe_insert("value", frame=frame)
found, _ = pairs()
ok("roof: a part that only changes shape is reported", ("beam", "roof") in found)

# what must not be reported
root = fresh()
box("ground", (2, 2, .2), (0, 0, 0), root)
box("post", (.1, .1, 1), (0, 0, .5), root)
move(box("pot", (.2, .2, .2), (0, 0, 0), root), [(1, (.5, 0, 1.0)), (30, (.5, 0, .199))])
move(root, [(1, (0, 0, 0)), (30, (0, 0, .1)), (60, (0, 0, 0))])
gone = box("gone", (.2, .2, .2), (0, 0, .5), root)
gone.hide_render = True
found, r = pairs()
ok(f"rest: a landing, a bobbing island and hidden parts are quiet {list(found)}", not found)
ok(f"rest: only the pot moves {r['moved']}", r["moved"] == ["pot"])

# two parts sunk into each other that fly off and tilt together are one body, but not a third that slides in it
root = fresh()
body = bpy.data.objects.new("body", None)
bpy.context.scene.collection.objects.link(body)
body.parent = root
box("nose", (.3, .3, .3), (0, 0, .55), body)
box("tank", (.4, .4, .8), (0, 0, .1), body)
move(box("bolt", (.1, .1, .1), (0, 0, 0), body), [(1, (0, 0, .5)), (30, (.15, 0, .5)), (60, (0, 0, .5))])
move(body, [(1, (0, 0, 0)), (30, (0, 0, .5)), (60, (0, 0, 0))])
for frame, turn in ((1, 0), (30, .3), (60, 0)):
    body.rotation_euler = (0, turn, 0)
    body.keyframe_insert("rotation_euler", frame=frame)
found, _ = pairs()
ok("body: parts that fly as one are quiet", ("nose", "tank") not in found)
ok("body: a part that slides inside them is not", ("bolt", "nose") in found)

# a fast part jumps over a thin one between two frames
root = fresh()
box("sheet", (1, 1, .01), (0, 0, 1.0), root)
move(box("ball", (.1, .1, .1), (0, 0, 0), root), [(1, (0, 0, 1.1)), (2, (0, 0, .9)), (60, (0, 0, .9))])
ok("step: whole frames miss it", not pairs()[0])
ok("step: half frames find it", ("ball", "sheet") in pairs(step=.5)[0])
ok("skip: a named part is left out", not pairs(step=.5, skip=["sheet"])[0])

if FAILED:
    raise SystemExit(f"{len(FAILED)} failed")
print("CHECK MOVING OK")
