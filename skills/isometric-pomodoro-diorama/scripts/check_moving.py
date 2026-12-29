"""Find parts that pass through each other while they move, in one cool's .blend. Saves nothing.

  blender -b --factory-startup coolN.blend -P check_moving.py -- [--step 1] [--frames FIRST LAST] [--skip PREFIX ...]

Every frame (--step 0.5: half frames too), each visible mesh that moves or changes shape, seen from the island (its bob
does not count), is tested against every other visible mesh. Shapes are read after the modifiers and shape keys, so
kelp, flapping wings and growing roofs count.

An overlap is listed as AWAY when the pair is not yet, or no longer, where it rests (the clip's first or last frame):
that is what looks like one part going through another. Parts that fly off together, as one body, are at rest. It is NOT enough to look for overlaps deeper than the resting
one: a part that is sunk into its neighbour in the finished picture hides them. Overlaps at rest are only counted.
  AWAY a | b  f FIRST-LAST n COUNT  worst f F  away PX  deep PX  rest PX  at X,Y
     away: how far the pair is from its resting place; deep: how far one is inside the other (an estimate; the sign of
     thin or open shells can be wrong); rest: the same at rest; at: where to look, in the 1080x1920 frame
Landings and things growing out of the ground are listed too: look at the frames before calling one a fault.
Fire, smoke, water, clouds and the island's underside are left out; so are parts that grow in place by "scatter"
(they are only obstacles).
"""
import argparse
import sys
import time

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

SKIP = ("fire_fx", "water_fx", "cloud", "backdrop", "underside")
NEAR = 6.0          # px: closer than this to its resting place, a pair counts as at rest
TOGETHER = 1.0      # px: two parts that fit their resting shape this well after one common move are one body
POINTS = 1000       # at most this many vertices are measured per part and frame


class Shape:
    def __init__(self, verts, tris):
        self.v, self.t = verts, tris
        self.lo, self.hi = verts.min(0), verts.max(0)
        self.box = None

    def crop(self, lo, hi):
        """The triangles near a box, as a search tree and their vertices."""
        if self.box is None:
            c = self.v[self.t]
            self.box = c.min(1), c.max(1)
        t = self.t[((self.box[0] <= hi) & (self.box[1] >= lo)).all(1)]
        if not len(t):
            return None
        used, index = np.unique(t, return_inverse=True)
        v = self.v[used]
        return BVHTree.FromPolygons(v.tolist(), index.reshape(-1, 3).tolist()), v


def arrays(mesh):
    mesh.calc_loop_triangles()
    v = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get("co", v)
    t = np.empty(len(mesh.loop_triangles) * 3, dtype=int)
    mesh.loop_triangles.foreach_get("vertices", t)
    return v.reshape(-1, 3), t.reshape(-1, 3)


def overlap(a, b):
    """None if the surfaces do not cross, else (depth, the deepest point)."""
    lo, hi = np.maximum(a.lo, b.lo), np.minimum(a.hi, b.hi)
    if (lo > hi).any():
        return None
    margin = 0.01
    p, q = a.crop(lo - margin, hi + margin), b.crop(lo - margin, hi + margin)
    if not p or not q or not p[0].overlap(q[0]):
        return None
    deep, at = 0.0, (lo + hi) / 2
    for tree, v in ((p[0], q[1]), (q[0], p[1])):
        v = v[((v >= lo) & (v <= hi)).all(1)]
        for x in v[::max(1, len(v) // POINTS)]:
            c, n, _, d = tree.find_nearest(x.tolist())
            if c is not None and d > deep and (x - np.array(c)) @ np.array(n) < 0:
                deep, at = d, x
    return deep, at


def one_body(now, rest):
    """How far (at most, over the points) the shapes are from having moved and turned as one rigid body."""
    a, b = now - now.mean(0), rest - rest.mean(0)
    u, _, w = np.linalg.svd(b.T @ a)
    turn = u @ np.diag([1, 1, np.sign(np.linalg.det(u @ w))]) @ w
    return np.linalg.norm(b @ turn - a, axis=1).max()


class Scene:
    def __init__(self, skip):
        self.scene = bpy.context.scene
        self.root = bpy.data.objects.get("island_root")
        if self.root is None:
            raise SystemExit("check_moving: no island_root; open a coolN.blend made by animate_theme.py --save")
        self.px = 1920 / self.scene.camera.data.ortho_scale
        self.parts = [o for o in self.scene.objects if o.type == "MESH" and not o.name.startswith(skip)]
        self.bends = {o.name for o in self.parts if o.modifiers or o.data.shape_keys}
        self.grows = {o.name for o in self.parts if any(m.name == "scatter_build" for m in o.modifiers)}
        self.still = {o.name: arrays(o.data) for o in self.parts if o.name not in self.bends}

    def at(self, frame):
        """Every visible part's shape, in the island's space."""
        self.scene.frame_set(int(frame), subframe=frame - int(frame))
        graph = bpy.context.evaluated_depsgraph_get()
        inv = np.array(self.root.evaluated_get(graph).matrix_world.inverted())
        shapes = {}
        for o in self.parts:
            e = o.evaluated_get(graph)
            if e.hide_render:
                continue
            if o.name in self.bends:
                v, t = arrays(e.to_mesh())
                e.to_mesh_clear()
            else:
                v, t = self.still[o.name]
            if len(t):
                m = inv @ np.array(e.matrix_world)
                shapes[o.name] = Shape(v @ m[:3, :3].T + m[:3, 3], t)
        return shapes

    def pixel(self, point):
        c = world_to_camera_view(self.scene, self.scene.camera, self.root.matrix_world @ Vector(point))
        return round(c.x * 1080), round((1 - c.y) * 1920)


def check(step=1.0, frames=None, skip=()):
    s = Scene(SKIP + tuple(skip))
    ends = s.scene.frame_start, s.scene.frame_end
    first, last = frames or ends
    rest = [s.at(f) for f in ends]

    def away(pair, now):
        """px between the pair's shapes now and at rest (0 if the two moved as one body); -1 if it never rests."""
        far = []
        for r in rest:
            if all(n in r and len(r[n].v) == len(now[n].v) for n in pair):
                a, b = (np.concatenate([shapes[n].v for n in pair]) for shapes in (now, r))
                d = np.linalg.norm(a - b, axis=1).max() * s.px
                far.append(0.0 if d > NEAR and one_body(a, b) * s.px < TOGETHER else d)
        return min(far) if far else -1.0

    before, hits, moved, start = {}, {}, set(), time.time()
    for frame in np.arange(first, last + 1e-6, step):
        now, active = s.at(float(frame)), []
        for n, shape in now.items():
            old = before.get(n)
            if old and len(old.v) == len(shape.v) and np.abs(old.v - shape.v).max() < 1e-6:
                now[n] = old
            elif n not in s.grows and before:
                active.append(n)
        moved.update(active)
        done = set()
        for a in active:
            for b in now:
                pair = tuple(sorted((a, b)))
                if a == b or pair in done:
                    continue
                done.add(pair)
                hit = overlap(now[a], now[b])
                if hit:
                    hits.setdefault(pair, []).append((float(frame), away(pair, now), hit[0] * s.px, s.pixel(hit[1])))
        before = now
    found = []
    for pair, all_ in hits.items():
        bad = [h for h in all_ if h[1] > NEAR or h[1] < 0]
        if bad:
            settled = [overlap(r[pair[0]], r[pair[1]]) for r in rest if all(n in r for n in pair)]
            found.append({"pair": pair, "first": bad[0][0], "last": bad[-1][0], "n": len(bad),
                          "worst": max(bad, key=lambda h: h[2]),
                          "rest": max((h[0] * s.px for h in settled if h), default=0.0)})
    found.sort(key=lambda f: f["first"])
    return {"found": found, "settled": len(hits) - len(found), "parts": len(s.parts), "moved": sorted(moved),
            "seconds": time.time() - start}


def main():
    p = argparse.ArgumentParser(prog="check_moving.py")
    p.add_argument("--step", type=float, default=1.0)
    p.add_argument("--frames", type=int, nargs=2)
    p.add_argument("--skip", nargs="*", default=[])
    a = p.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    r = check(a.step, a.frames, a.skip)
    print(f"CHECKED cool {bpy.context.scene.get('cool')}: {r['parts']} parts, {len(r['moved'])} move, "
          f"{r['seconds']:.0f} s; {len(r['found'])} pairs overlap away from their place, {r['settled']} only at rest")
    for f in r["found"]:
        w = f["worst"]
        print(f"AWAY {f['pair'][0]} | {f['pair'][1]}  f {f['first']:g}-{f['last']:g} n {f['n']}  worst f {w[0]:g}  "
              f"away {w[1]:.0f}  deep {w[2]:.0f}  rest {f['rest']:.0f}  at {w[3][0]},{w[3][1]}")


if __name__ == "__main__":
    main()
