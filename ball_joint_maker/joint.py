# joint.py - Creating joints, updating previews, cutouts / entries and the edited joint
#
# Parts (parent / child):
#   Single joint                 Double joint
#   Ball ─┬─ Stem ── StemCutter  Ball ─┬─ Link (STEM role, Stretch To the child ball) ── LinkCutter
#         ├─ BallCutter                ├─ ChildBall ── ChildBallCutter ─┬─ ChildCutout
#         ├─ Cutout                    │                                └─ ChildEntry
#         └─ Entry                     ├─ BallCutter, Cutout, Entry
#
# The child ball can be moved freely with G (or by its Distance value); the link follows it.
#
# How values are kept:
#   Each joint has its own shape values, stored on its collection. Joints never share values.
#   The UI shows and edits the values of the edited joint; with no edited joint it shows the
#   values for the next new joint. A new joint copies the values on screen when it is created
#   and is independent from then on.
#   Position and rotation live on the objects, not in the values. Update Preview only replaces
#   mesh data, so transforms, parenting and target modifiers stay as they are.

import math

import bpy
from mathutils import Matrix, Vector

from . import booleans, core, shapes


# ------------------------------------------------------------
# Edited joint and displayed values
# ------------------------------------------------------------
def edited_index(scene):
    """Index of the edited joint, or None if its ball no longer exists."""
    idx = scene.bjg.edited_joint
    if idx and core.part(idx, 'BALL') is not None:
        return idx
    return None


def params_for(index):
    coll = core.joint_collection(index)
    return coll.bjg.params if coll is not None else None


def joint_data(index):
    coll = core.joint_collection(index)
    return coll.bjg if coll is not None else None


def is_double(index):
    data = joint_data(index)
    return data is not None and data.joint_type == 'DOUBLE'


def displayed_type(scene):
    """Type of the edited joint, or of the next new joint when none is edited."""
    idx = edited_index(scene)
    if idx is not None:
        data = joint_data(idx)
        if data is not None:
            return data.joint_type
    return scene.bjg.new_joint_type


def displayed_params(scene):
    idx = edited_index(scene)
    if idx is not None:
        p = params_for(idx)
        if p is not None:
            return p
    return scene.bjg.template


def mark_built(index):
    data = joint_data(index)
    if data is not None:
        data.built_signature = data.params.signature()


def is_stale(index):
    """True when values changed since the last build (never for joints whose stem was applied)."""
    data = joint_data(index)
    if data is None or core.part(index, 'STEM') is None:
        return False
    return data.built_signature != data.params.signature()


def select_joint(context, index):
    """Make the joint the edited one and select its ball (unless the ball is hidden)."""
    context.scene.bjg.edited_joint = index
    ball = core.part(index, 'BALL')
    if ball is not None and not core.is_hidden(ball):
        for obj in context.selected_objects:
            obj.select_set(False)
        ball.select_set(True)
        context.view_layer.objects.active = ball


def follow_active():
    """When the active object changes, make its joint the edited joint.
    Objects that do not belong to a joint (such as targets) leave it unchanged."""
    context = bpy.context
    scene = getattr(context, "scene", None)
    view_layer = getattr(context, "view_layer", None)
    if scene is None or view_layer is None or not hasattr(scene, "bjg"):
        return
    idx = core.index_of(view_layer.objects.active)
    if idx is not None and scene.bjg.edited_joint != idx:
        scene.bjg.edited_joint = idx


def joint_state(index):
    """Status text for the UI."""
    if core.part(index, 'STEM') is None:
        state = "stem applied"
    else:
        state = "editing"
    if core.part(index, 'BALL_CUTTER') is None:
        state += ", finalized"
    def names(side):
        targets = booleans.targets_using(index, side)
        return ", ".join(t.name for t in targets) if targets else "none"

    if is_double(index):
        return state, f"parent: {names('PARENT')} / child: {names('CHILD')}"
    return state, names('PARENT')


# ------------------------------------------------------------
# Create
# ------------------------------------------------------------
def _spawn_location(context):
    active = context.view_layer.objects.active
    if active is not None and active.select_get():
        return active.matrix_world.translation.copy()
    if context.selected_objects:
        return context.selected_objects[0].matrix_world.translation.copy()
    return context.scene.cursor.location.copy()


def _put(coll, index, role, mesh, parent, local):
    """Create the part under `parent` at `local`, or only replace its mesh if it already exists
    (so its position and rotation are kept)."""
    obj = core.part(index, role)
    if obj is None:
        obj = core.new_part(coll, index, role, mesh)
        core.set_parent(obj, parent, local)
    else:
        core.replace_mesh(obj, mesh)
    return obj


def _cutter(coll, index, role, base, clearance, round_xy=False):
    mesh = shapes.cutter_mesh(base.data, core.world_matrix(base).to_scale(), clearance,
                              core.part_name(index, role), round_xy)
    obj = core.part(index, role)
    if obj is None:
        obj = core.new_part(coll, index, role, mesh)
    else:
        core.replace_mesh(obj, mesh)
    core.set_parent(obj, base)   # cutters always follow their base part exactly
    return obj


def _make_cutters(coll, index, p, ball, stem, child=None):
    ball_cutter = _cutter(coll, index, 'BALL_CUTTER', ball, p.clearance, p.ball_shape != 'CUBE')
    stem_cutter = _cutter(coll, index, 'STEM_CUTTER', stem, p.clearance)
    booleans.set_boolean(ball_cutter, booleans.CUTTER_UNION, stem_cutter, 'UNION')
    if child is not None:
        child_cutter = _cutter(coll, index, 'CHILD_BALL_CUTTER', child, p.clearance,
                               p.child_ball_shape != 'CUBE')
        booleans.set_boolean(child_cutter, booleans.CUTTER_UNION, stem_cutter, 'UNION')
    for role in booleans.EXTRA_UNIONS:          # keep the cutouts / entries merged in
        booleans.link_extra(index, role)


LINK_REST = Matrix.Rotation(-math.pi / 2.0, 4, 'X')   # link's +Y points at the child ball (-Z)
FOLLOW_CONSTRAINT = "BJG_Follow_ChildBall"


def _setup_link(link, child, distance):
    link.matrix_basis = LINK_REST.copy()
    con = link.constraints.get(FOLLOW_CONSTRAINT)
    if con is None:
        con = link.constraints.new('STRETCH_TO')
        con.name = FOLLOW_CONSTRAINT
    con.target = child
    con.rest_length = distance
    con.volume = 'NO_VOLUME'
    con.keep_axis = 'PLANE_X'


def _build(scene, index, spawn=None):
    """Create the joint's parts, or rebuild their meshes from the values."""
    coll = core.ensure_joint_collection(scene, index)
    data = coll.bjg
    p = data.params
    n = core.part_name

    ball = _put(coll, index, 'BALL', shapes.ball_mesh(p, n(index, 'BALL')), None, None)
    if spawn is not None:
        ball.matrix_world = Matrix.Translation(spawn)

    child = None
    if data.joint_type == 'DOUBLE':
        child = _put(coll, index, 'CHILD_BALL', shapes.ball_mesh(shapes.ChildView(p), n(index, 'CHILD_BALL')),
                     ball, Matrix.Translation((0.0, 0.0, -p.child_distance)))
        distance = max(data.distance, 0.01)
        stem = _put(coll, index, 'STEM', shapes.link_mesh(p, distance, n(index, 'STEM')), ball, LINK_REST)
        _setup_link(stem, child, distance)
    else:
        stem = _put(coll, index, 'STEM', shapes.stem_mesh(p, n(index, 'STEM')), ball, None)

    booleans.set_boolean(ball, booleans.MALE_UNION, stem, 'UNION')
    if child is not None:
        booleans.set_boolean(ball, booleans.CHILD_UNION, child, 'UNION')
    _make_cutters(coll, index, p, ball, stem, child)

    for role in EXTRAS:   # cutouts / entries that are on
        obj = core.part(index, role)
        if obj is not None:
            core.replace_mesh(obj, _extra_mesh(p, role, n(index, role)))
    apply_preview_visibility(scene)
    mark_built(index)
    return ball


def create_joint(context, joint_type=None):
    scene = context.scene
    index = core.free_index()
    if index is None:
        raise core.JointError(f"Maximum of {core.MAX_JOINTS} joints reached")

    source = displayed_params(scene)   # build from the values shown on screen
    scene.bjg.template.copy_from(source)
    coll = core.ensure_joint_collection(scene, index)
    data = coll.bjg
    data.params.copy_from(scene.bjg.template)
    data.joint_type = joint_type or scene.bjg.new_joint_type
    for flag, has_key, _m in EXTRAS.values():   # reset when reusing a free slot
        setattr(data, has_key, False)
        setattr(data, flag, False)               # no parts yet, so nothing is created

    _build(scene, index, spawn=_spawn_location(context))
    select_joint(context, index)
    return index


# ------------------------------------------------------------
# Update Preview
# ------------------------------------------------------------
def rebuild_joint(context, index):
    """Rebuild the meshes from this joint's values. Returns a message (raises JointError on failure)."""
    label = core.joint_label(index)
    if core.part(index, 'BALL') is None:
        raise core.JointError(f"{label}: ball not found")
    if core.part(index, 'STEM') is None:
        raise core.JointError(f"{label}: the stem has been applied, the shape can no longer be updated")
    _build(context.scene, index)   # cutters are recreated if removed by Finalize
    return f"{label} updated"


# ------------------------------------------------------------
# Cutout and Entry (extra cutters that are children of the ball and follow it)
# ------------------------------------------------------------
# role -> (on/off flag, "has remembered matrix" flag, matrix property)
EXTRAS = {
    'CUTOUT': ("use_cutout", "has_cutout_matrix", "cutout_matrix"),
    'ENTRY': ("use_entry", "has_entry_matrix", "entry_matrix"),
    'CHILD_CUTOUT': ("use_child_cutout", "has_child_cutout_matrix", "child_cutout_matrix"),
    'CHILD_ENTRY': ("use_child_entry", "has_child_entry_matrix", "child_entry_matrix"),
}
CHILD_EXTRAS = ('CHILD_CUTOUT', 'CHILD_ENTRY')


def _extra_mesh(p, role, name):
    values = shapes.ChildView(p) if role in CHILD_EXTRAS else p
    if role.endswith('CUTOUT'):
        return shapes.cutout_mesh(values, name)
    return shapes.entry_mesh(values, name)


def _extra_host(index, role):
    """Object the cutout / entry is parented to. Child-side ones hang on the child ball cutter,
    which stays in place even after Apply Stem removes the child ball."""
    return core.part(index, 'CHILD_BALL_CUTTER' if role in CHILD_EXTRAS else 'BALL')


def _default_extra_matrix(index, role, host):
    """Cutouts start centered. In a double joint an entry starts aimed along the link (toward
    the other ball, where the link leaves the socket); in a single joint it starts along the stem's initial direction (-Z)."""
    if not role.endswith('ENTRY') or not is_double(index):
        return Matrix.Identity(4)
    other = core.part(index, 'BALL' if role in CHILD_EXTRAS else 'CHILD_BALL')
    if other is None:
        return Matrix.Identity(4)
    v = core.world_matrix(host).inverted() @ core.world_matrix(other).translation
    if v.length < 1e-6:
        return Matrix.Identity(4)
    return Vector((0.0, 0.0, -1.0)).rotation_difference(v.normalized()).to_matrix().to_4x4()


def _remember_matrix(index, role):
    obj = core.part(index, role)
    data = joint_data(index)
    if obj is None or data is None:
        return
    _flag, has_key, mat_key = EXTRAS[role]
    setattr(data, mat_key, core.matrix_to_list(obj.matrix_basis))
    setattr(data, has_key, True)


def _create_extra(scene, index, host, role):
    coll = core.ensure_joint_collection(scene, index)
    data = coll.bjg
    _flag, has_key, mat_key = EXTRAS[role]
    obj = core.new_part(coll, index, role, _extra_mesh(data.params, role, core.part_name(index, role)))
    local = (core.list_to_matrix(getattr(data, mat_key)) if getattr(data, has_key)
             else _default_extra_matrix(index, role, host))
    core.set_parent(obj, host, local)
    booleans.link_extra(index, role)   # targets that use the socket get it automatically
    return obj


def sync_extra(context, index, role):
    """Create or remove a cutout / entry to match its Use setting."""
    scene = context.scene
    data = joint_data(index)
    if data is None:
        return
    flag = EXTRAS[role][0]
    host = _extra_host(index, role)
    obj = core.part(index, role)
    if getattr(data, flag) and host is not None and obj is None:
        obj = _create_extra(scene, index, host, role)
        apply_preview_visibility(scene)
        if not core.is_hidden(obj):
            for o in context.selected_objects:
                o.select_set(False)
            obj.select_set(True)
            context.view_layer.objects.active = obj
    elif not getattr(data, flag) and obj is not None:
        _remember_matrix(index, role)
        booleans.unlink_extra(index, role)
        core.delete_object(obj)


def sync_cutout(context, index):
    sync_extra(context, index, 'CUTOUT')


def sync_entry(context, index):
    sync_extra(context, index, 'ENTRY')


# ------------------------------------------------------------
# Visibility
# ------------------------------------------------------------
def apply_preview_visibility(scene):
    show = scene.bjg.show_preview
    for obj in bpy.data.objects:
        role = core.role_of(obj)
        if role in core.CUTTER_ROLES:
            core.set_hidden(obj, not show)
        elif role is None and obj.type == 'MESH':
            for m in obj.modifiers:
                if m.type == 'BOOLEAN' and m.name.startswith(booleans.TARGET_PREFIXES):
                    m.show_viewport = show
                    m.show_render = show


# ------------------------------------------------------------
# Finalize (also turns Use Cutout / Use Entry off)
# ------------------------------------------------------------
def finalize_joint(context, index):
    n = booleans.finalize(context, index)
    if n:
        data = joint_data(index)
        if data is not None:
            for flag, has_key, _m in EXTRAS.values():
                setattr(data, has_key, False)
                setattr(data, flag, False)
    return n


# ------------------------------------------------------------
# Scaling a ball or the stem / link directly (S key) updates the values
# ------------------------------------------------------------
SCALE_ROLES = ('BALL', 'CHILD_BALL', 'STEM')


def _is_scaled(obj):
    return any(abs(s - 1.0) > 1e-6 for s in obj.scale)


def _strongest(*factors):
    """The factor that changed most (so scaling one axis, or all, both work)."""
    return max(factors, key=lambda f: abs(f - 1.0))


def scaled_parts():
    out = []
    for obj in bpy.data.objects:
        if core.role_of(obj) in SCALE_ROLES and _is_scaled(obj):
            idx = core.index_of(obj)
            if idx is not None and core.part(idx, 'STEM') is not None:   # still editable
                out.append(obj)
    return out


def take_scale_into_values(context):
    """Move the scale of directly scaled balls / stems / links into the joint's values, reset the
    scale to 1 and rebuild. Returns the indices that were rebuilt."""
    done = set()
    for obj in scaled_parts():
        idx = core.index_of(obj)
        p = params_for(idx)
        if p is None:
            continue
        role = core.role_of(obj)
        sx, sy, sz = (abs(v) for v in obj.scale)
        if role == 'BALL':
            p.ball_radius *= _strongest(sx, sy, sz)
        elif role == 'CHILD_BALL':
            p.child_ball_radius *= _strongest(sx, sy, sz)
        elif is_double(idx):          # link: local Y is its length (set by the distance)
            p.stem_radius *= _strongest(sx, sz)
        else:                         # stem: X / Y thickness, Z length
            p.stem_radius *= _strongest(sx, sy)
            p.stem_length *= sz
        obj.scale = (1.0, 1.0, 1.0)
        done.add(idx)
    for idx in sorted(done):
        rebuild_joint(context, idx)
    return sorted(done)
