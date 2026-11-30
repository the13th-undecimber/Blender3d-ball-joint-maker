# shapes.py - Mesh generation for all parts (built directly with bmesh, no bpy.ops)
#
# To change a shape or add a new one, only this file needs editing.
# Every function returns a new Mesh datablock and never touches objects or the scene.

import math

import bmesh
import bpy
from mathutils import Matrix, Vector

TAPER_SHAPES = {'CYLINDER', 'CUBE', 'FLAT_CYLINDER'}  # shapes that support top/bottom scaling
_EPS = 1e-9


# ------------------------------------------------------------
# Internal
# ------------------------------------------------------------
def _add_unit_primitive(bm, kind, segments):
    """Add a primitive that spans -1..+1 on every axis."""
    if kind == 'SPHERE':
        bmesh.ops.create_uvsphere(bm, u_segments=segments,
                                  v_segments=max(3, segments // 2), radius=1.0)
    elif kind == 'CUBE':
        bmesh.ops.create_cube(bm, size=2.0)
    else:  # CYLINDER / FLAT_CYLINDER
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments,
                              radius1=1.0, radius2=1.0, depth=2.0)


def _taper(bm, top, bottom):
    """Scale XY linearly along Z (bottom face x bottom, top face x top)."""
    if top == 1.0 and bottom == 1.0:
        return
    for v in bm.verts:
        t = (v.co.z + 1.0) * 0.5
        f = bottom + (top - bottom) * t
        v.co.x *= f
        v.co.y *= f


def _to_mesh(bm, name):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return mesh


def _taper_factors(use_top, top, use_bottom, bottom):
    return (top if use_top else 1.0), (bottom if use_bottom else 1.0)


# ------------------------------------------------------------
# Child side of a double joint
# ------------------------------------------------------------
class ChildView:
    """Reads the child ball's values under the normal names (child_ball_radius -> ball_radius,
    child_use_ball_top_scale -> use_ball_top_scale, ...), so the same mesh functions build both
    balls. Values without a child version (segments, clearance, stem) are shared."""

    def __init__(self, params):
        self._p = params

    def __getattr__(self, key):
        child_key = "child_" + key
        if child_key in self._p.bl_rna.properties:
            return getattr(self._p, child_key)
        return getattr(self._p, key)


class _Override:
    """Values with a few of them replaced."""

    def __init__(self, params, **values):
        self._p = params
        self._v = values

    def __getattr__(self, key):
        if key in self._v:
            return self._v[key]
        return getattr(self._p, key)


# ------------------------------------------------------------
# Public functions
# ------------------------------------------------------------
def ball_mesh(p, name):
    """Ball centered on the origin. Radius r (cylinder height 2r, cube edge 2r)."""
    bm = bmesh.new()
    _add_unit_primitive(bm, p.ball_shape, p.segments)
    if p.ball_shape != 'CUBE':
        # turn by an odd fraction of a segment so the ball's vertical edges never line up with the
        # stem / link (whole segments), a square stem's corners (45 deg) or the entry (quarter
        # segment); lined-up edges broke the Boolean
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0), verts=bm.verts,
                         matrix=Matrix.Rotation(2.0 * math.pi * 0.37 / p.segments, 3, 'Z'))
    if p.ball_shape in TAPER_SHAPES:
        _taper(bm, *_taper_factors(p.use_ball_top_scale, p.ball_top_scale,
                                   p.use_ball_bottom_scale, p.ball_bottom_scale))
    r = p.ball_radius
    bmesh.ops.scale(bm, vec=(r, r, r), verts=bm.verts)
    return _to_mesh(bm, name)


def stem_mesh(p, name):
    """Stem whose top sits at the origin (the ball center) plus Z offset, extending down by its length.
    Because the origin is the ball center, rotating the stem pivots it around the ball."""
    bm = bmesh.new()
    _add_unit_primitive(bm, p.stem_shape, p.segments)
    if p.stem_shape in TAPER_SHAPES:
        _taper(bm, *_taper_factors(p.use_stem_top_scale, p.stem_top_scale,
                                   p.use_stem_bottom_scale, p.stem_bottom_scale))
    r = p.stem_radius
    ry = r * p.stem_flat_ratio if p.stem_shape == 'FLAT_CYLINDER' else r
    half = p.stem_length * 0.5
    bmesh.ops.scale(bm, vec=(r, ry, half), verts=bm.verts)
    bmesh.ops.translate(bm, vec=(0.0, 0.0, p.stem_z_offset - half), verts=bm.verts)
    return _to_mesh(bm, name)


def link_mesh(p, distance, name):
    """Link of a double joint: the stem shape running from the parent ball center (origin) along +Y
    for `distance`. The object is rotated so +Y points at the child ball; Stretch To keeps it there."""
    mesh = stem_mesh(_Override(p, stem_length=max(distance, 0.01), stem_z_offset=0.0), name)
    mesh.transform(Matrix.Rotation(math.pi / 2.0, 4, 'X'))   # -Z (stem direction) -> +Y
    mesh.update()
    return mesh


def cutter_mesh(base_mesh, world_scale, clearance, name, round_xy=False):
    """Copy of base_mesh scaled about its bounding-box center so that each axis grows by
    `clearance` (added to the diameter). world_scale is the base object's world scale, so the
    size is measured in world units. round_xy: the part is round in XY (sphere / cylinder ball),
    so X and Y use its true diameter rather than the box, which depends on where the vertices sit."""
    bm = bmesh.new()
    bm.from_mesh(base_mesh)
    if bm.verts:
        lo = Vector(tuple(min(v.co[a] for v in bm.verts) for a in range(3)))
        hi = Vector(tuple(max(v.co[a] for v in bm.verts) for a in range(3)))
        center = (lo + hi) * 0.5
        if round_xy:
            center.x = center.y = 0.0
            rxy = max(math.hypot(v.co.x, v.co.y) for v in bm.verts)
            lo.x, hi.x, lo.y, hi.y = -rxy, rxy, -rxy, rxy
        factors = []
        for a in range(3):
            size = (hi[a] - lo[a]) * abs(world_scale[a])
            factors.append((size + clearance) / size if size > _EPS else 1.0)
        for v in bm.verts:
            d = v.co - center
            v.co = center + Vector((d.x * factors[0], d.y * factors[1], d.z * factors[2]))
    return _to_mesh(bm, name)


def entry_mesh(p, name):
    """Entry: the opening the ball is pushed through. Starts at the ball center and runs along -Z
    (the stem direction). The neck keeps its size up to the cavity surface, so the narrowest opening
    really is `neck`; a cone then widens to `mouth` at the outer end."""
    ball_d = 2.0 * p.ball_radius
    neck = 0.5 * ball_d * p.entry_neck
    cavity = p.ball_radius + 0.5 * p.clearance
    length = max(p.entry_length, cavity + 0.01)
    if p.entry_shape == 'CONE':
        mouth = 0.5 * ball_d * max(p.entry_mouth, p.entry_neck)
        profile = [(0.0, neck), (-cavity, neck), (-length, mouth)]
    else:
        profile = [(0.0, neck), (-length, neck)]
    segs = max(32, p.segments)
    bm = bmesh.new()
    rings = []
    for z, r in profile:
        # quarter-segment phase: never lines up with the ball (half) or the stem (zero)
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * (i + 0.25) / segs),
                                    r * math.sin(2 * math.pi * (i + 0.25) / segs), z)) for i in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            bm.faces.new((a[i], a[j], b[j], b[i]))
    bm.faces.new(list(reversed(rings[-1])))
    bm.faces.new(rings[0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _to_mesh(bm, name)


def cutout_mesh(p, name):
    """Cutout centered on the origin. BOX is X*Y*Z; CYLINDER runs along Y (cross-section X*Z)."""
    bm = bmesh.new()
    if p.cutout_shape == 'CYLINDER':
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32,
                              radius1=0.5, radius2=0.5, depth=1.0)
        bmesh.ops.rotate(bm, cent=(0.0, 0.0, 0.0),
                         matrix=Matrix.Rotation(math.pi / 2.0, 3, 'X'), verts=bm.verts)
    else:
        bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(p.cutout_sx, p.cutout_sy, p.cutout_sz), verts=bm.verts)
    return _to_mesh(bm, name)
