# Ball Joint Maker (Blender 4.2+ extension)
#
# Files:
#   core.py      shared helpers: names, tags, collections, deletion, parenting
#   shapes.py    mesh generation for ball / stem / cutters / cutout
#   props.py     properties (per-joint shape values, edited joint, preferences)
#   joint.py     creating joints (single / double), Update Preview, cutouts / entries,
#                following the active object, scale-to-values
#   booleans.py  adding and applying Boolean modifiers (Apply Stem, Finalize)
#   operators.py button actions
#   ui.py        sidebar panels
#
# Add-on metadata lives in blender_manifest.toml.

import bpy
from bpy.app.handlers import persistent

from . import core, joint, operators, props, ui

_classes = (*props.classes, *operators.classes, *ui.classes)
_msgbus_owner = object()
_keymaps = []  # (keymap, item) pairs added by this add-on

# Shortcut for Update Preview. "3D View Generic" works with the mouse over the viewport or the sidebar.
# Ctrl+Shift+U is not used by Blender's default keymap (checked for 4.2 / 5.0 / 5.1).
SHORTCUT_KEYMAP = "3D View Generic"
SHORTCUT = dict(type='U', value='PRESS', ctrl=True, shift=True)


def _add_keymaps():
    kc = bpy.context.window_manager.keyconfigs.addon
    if kc is None:  # background mode has no add-on keyconfig
        return
    km = kc.keymaps.new(name=SHORTCUT_KEYMAP, space_type='VIEW_3D')
    kmi = km.keymap_items.new(operators.BJG_OT_rebuild_preview.bl_idname, **SHORTCUT)
    _keymaps.append((km, kmi))


def _remove_keymaps():
    for km, kmi in _keymaps:
        try:
            km.keymap_items.remove(kmi)
        except (ReferenceError, RuntimeError):
            pass
    _keymaps.clear()


def _subscribe():
    """Watch the active object so the edited joint follows the selection."""
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    bpy.msgbus.subscribe_rna(
        key=(bpy.types.LayerObjects, "active"),
        owner=_msgbus_owner,
        args=(),
        notify=joint.follow_active,
    )


@persistent
def _on_load(_dummy):
    _subscribe()  # subscriptions are cleared when a file is loaded


# ---- Scaling a ball / stem / link with S updates the values ----
# A depsgraph handler notices the scale change; a timer waits until the transform is
# confirmed (no transform operator running) and then moves the scale into the values.
_scale_pending = False


def _transform_running():
    for win in bpy.context.window_manager.windows:
        for op in win.modal_operators:
            if op.bl_idname.startswith("TRANSFORM_OT"):
                return True
    return False


def _take_scale():
    global _scale_pending
    if _transform_running():
        return 0.2
    _scale_pending = False
    try:
        if joint.take_scale_into_values(bpy.context):
            bpy.ops.ed.undo_push(message="Ball Joint: scale to values")
    except (core.JointError, RuntimeError):
        pass
    return None


@persistent
def _on_depsgraph(scene, depsgraph):
    global _scale_pending
    if _scale_pending:
        return
    for upd in depsgraph.updates:
        if upd.is_updated_transform and isinstance(upd.id, bpy.types.Object):
            obj = upd.id.original
            if core.role_of(obj) in joint.SCALE_ROLES and joint._is_scaled(obj):
                _scale_pending = True
                bpy.app.timers.register(_take_scale, first_interval=0.2)
                return


def register():
    for cls in _classes:
        bpy.utils.register_class(cls)
    props.register()
    _add_keymaps()
    _subscribe()
    bpy.app.handlers.load_post.append(_on_load)
    bpy.app.handlers.depsgraph_update_post.append(_on_depsgraph)


def unregister():
    if _on_depsgraph in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.remove(_on_depsgraph)
    if bpy.app.timers.is_registered(_take_scale):
        bpy.app.timers.unregister(_take_scale)
    if _on_load in bpy.app.handlers.load_post:
        bpy.app.handlers.load_post.remove(_on_load)
    bpy.msgbus.clear_by_owner(_msgbus_owner)
    _remove_keymaps()
    props.unregister()
    for cls in reversed(_classes):
        bpy.utils.unregister_class(cls)
