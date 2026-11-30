# booleans.py - Adding Boolean previews (non-destructive) and applying them (Apply Stem, Finalize)
#
# Modifier names:
#   Ball        : BJG_Union_Stem        (ball + stem; double joint: + link)
#                 BJG_Union_ChildBall   (double joint: + child ball)
#   Ball cutter : BJG_CutterUnion_Stem  (ball cutter + stem / link cutter)
#                 BJG_CutterUnion_Cutout / BJG_CutterUnion_Entry (+ cutout / entry, when used)
#   Child ball cutter (double joint): the same three unions with the child cutout / entry
#   Target      : BJG_Socket_J###       (target - ball cutter)
#                 BJG_Socket_J###_Child (double joint, child target - child ball cutter)
#
# Everything that cuts the target is merged into the ball cutter first, so each target gets a single
# Boolean. Stacking several Boolean modifiers on the target produced broken (non-manifold) results.
#
# Applying does not use bpy.ops: only the wanted modifiers are enabled, the evaluated result is
# turned into a mesh, and that mesh replaces the object's data.

import bpy

from . import core

MALE_UNION = "BJG_Union_Stem"
CHILD_UNION = "BJG_Union_ChildBall"   # double joints: parent ball + child ball
CUTTER_UNION = "BJG_CutterUnion_Stem"
TARGET_PREFIXES = ("BJG_Socket_",)

# side -> the cutter that carries everything cutting that side's target
SIDE_CUTTER = {'PARENT': 'BALL_CUTTER', 'CHILD': 'CHILD_BALL_CUTTER'}


def socket_mod_name(index, side='PARENT'):
    name = f"BJG_Socket_{core.joint_label(index)}"
    return name + "_Child" if side == 'CHILD' else name


# extra cutters merged into a ball cutter: role -> (ball cutter role, union modifier name)
EXTRA_UNIONS = {
    'CUTOUT': ('BALL_CUTTER', "BJG_CutterUnion_Cutout"),
    'ENTRY': ('BALL_CUTTER', "BJG_CutterUnion_Entry"),
    'CHILD_CUTOUT': ('CHILD_BALL_CUTTER', "BJG_CutterUnion_Cutout"),
    'CHILD_ENTRY': ('CHILD_BALL_CUTTER', "BJG_CutterUnion_Entry"),
}


def link_extra(index, role):
    """Merge the cutout / entry into its ball cutter (if both exist)."""
    host_role, mod_name = EXTRA_UNIONS[role]
    host = core.part(index, host_role)
    extra = core.part(index, role)
    if host is not None and extra is not None:
        set_boolean(host, mod_name, extra, 'UNION')


def unlink_extra(index, role):
    host_role, mod_name = EXTRA_UNIONS[role]
    host = core.part(index, host_role)
    if host is not None:
        remove_modifier(host, mod_name)


# ------------------------------------------------------------
# Add
# ------------------------------------------------------------
def set_boolean(obj, name, operand, operation, show=True):
    mod = obj.modifiers.get(name)
    if mod is not None and mod.type != 'BOOLEAN':
        obj.modifiers.remove(mod)
        mod = None
    if mod is None:
        mod = obj.modifiers.new(name, 'BOOLEAN')
    mod.operation = operation
    mod.solver = 'EXACT'
    mod.use_self = False
    mod.use_hole_tolerant = True
    mod.object = operand
    mod.show_viewport = show
    mod.show_render = show
    return mod


def remove_modifier(obj, name):
    mod = obj.modifiers.get(name)
    if mod is not None:
        obj.modifiers.remove(mod)


def is_target(obj):
    return obj.type == 'MESH' and not core.is_generated(obj) and not core.is_backup(obj)


def targets_using(index, side=None):
    """Targets with this joint's socket preview (side None = either side)."""
    sides = (side,) if side else tuple(SIDE_CUTTER)
    names = [socket_mod_name(index, s) for s in sides]
    return [o for o in bpy.data.objects if is_target(o) and any(n in o.modifiers for n in names)]


def attach_to_target(target, index, show, side='PARENT'):
    """Add one side's socket preview to the target (cutout / entry ride along inside the
    ball cutter). Returns 1 if added."""
    cutter = core.part(index, SIDE_CUTTER[side])
    if cutter is None:
        return 0
    set_boolean(target, socket_mod_name(index, side), cutter, 'DIFFERENCE', show)
    return 1


# ------------------------------------------------------------
# Apply
# ------------------------------------------------------------
def bake_modifiers(context, obj, names):
    """Bake only the modifiers in `names` into the mesh and remove them.
    Other modifiers stay untouched, in stack order. Returns True if anything was baked."""
    names = [n for n in names if n in obj.modifiers]
    if not names:
        return False
    if obj.data.shape_keys is not None:
        raise core.JointError(f"{obj.name} has shape keys and cannot be applied")

    states = {m.name: m.show_viewport for m in obj.modifiers}
    was_hidden = core.is_hidden(obj)
    try:
        for m in obj.modifiers:
            m.show_viewport = m.name in names
        if was_hidden:
            core.set_hidden(obj, False)
        depsgraph = context.evaluated_depsgraph_get()
        depsgraph.update()
        mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(depsgraph))
    finally:
        for m in obj.modifiers:
            if m.name in states:
                m.show_viewport = states[m.name]
        if was_hidden:
            core.set_hidden(obj, True)

    for n in names:
        remove_modifier(obj, n)
    core.replace_mesh(obj, mesh)
    return True


def backup_target(scene, target):
    """Before the first Finalize, keep a hidden copy of the target without modifiers."""
    if target.get(core.BACKUP_DONE_KEY, False):
        return
    dup = target.copy()
    dup.data = target.data.copy()
    while dup.modifiers:
        dup.modifiers.remove(dup.modifiers[0])
    dup.name = f"{target.name}_preFinalize"
    dup[core.BACKUP_KEY] = True
    scene.collection.objects.link(dup)
    core.set_hidden(dup, True)
    dup.hide_render = True
    target[core.BACKUP_DONE_KEY] = True


def confirm_male(context, index):
    """Merge the stem (double joint: link and child ball) into the ball and delete them.
    The cutters stay where they are, now as children of the ball."""
    ball = core.part(index, 'BALL')
    stem = core.part(index, 'STEM')
    if ball is None or stem is None:
        return False
    child = core.part(index, 'CHILD_BALL')
    stem_cutter = core.part(index, 'STEM_CUTTER')
    child_cutter = core.part(index, 'CHILD_BALL_CUTTER')
    # evaluated positions, because the link follows the child ball through a constraint
    if stem_cutter is not None and stem_cutter.parent == stem:
        core.reparent_keep_evaluated(context, stem_cutter, ball)
    if child is not None and child_cutter is not None and child_cutter.parent == child:
        core.reparent_keep_evaluated(context, child_cutter, ball)
    bake_modifiers(context, ball, [MALE_UNION, CHILD_UNION])
    core.delete_object(stem)
    core.delete_object(child)
    return True


def finalize(context, index):
    """Apply this joint's socket to every target that previews it, then delete the cutters.
    Returns the number of targets. Nothing is deleted when there is no target."""
    targets = targets_using(index)
    if not targets:
        return 0
    names = [socket_mod_name(index, side) for side in SIDE_CUTTER]
    for tgt in targets:
        backup_target(context.scene, tgt)
        bake_modifiers(context, tgt, names)
    for role in core.CUTTER_ROLES:
        core.delete_object(core.part(index, role))
    return len(targets)
