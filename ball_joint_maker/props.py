# props.py - Property definitions
#
#   BJG_ShapeParams  : one full set of shape parameters
#   BJG_JointData    : stored on each joint's collection (index, its own shape values, cutout state)
#   BJG_SceneSettings: stored on the scene (edited joint, values for the next new joint, preview toggle)

import bpy
from bpy.props import (BoolProperty, EnumProperty, FloatProperty,
                       FloatVectorProperty, IntProperty, PointerProperty, StringProperty)

from mathutils import Vector

from . import core
from .core import MAX_JOINTS

_SKIP = {"rna_type", "name"}


def _on_cutout_toggle(self, context):
    from . import joint
    joint.sync_extra(context, self.index, 'CUTOUT')


def _on_entry_toggle(self, context):
    from . import joint
    joint.sync_extra(context, self.index, 'ENTRY')


def _on_child_cutout_toggle(self, context):
    from . import joint
    joint.sync_extra(context, self.index, 'CHILD_CUTOUT')


def _on_child_entry_toggle(self, context):
    from . import joint
    joint.sync_extra(context, self.index, 'CHILD_ENTRY')


JOINT_TYPES = (
    ('SINGLE', "Single", "One ball with a stem"),
    ('DOUBLE', "Double", "Parent ball and child ball joined by a link (each ball sits in its own target)"),
)


def _on_preview_toggle(self, context):
    from . import joint
    joint.apply_preview_visibility(context.scene)


class BJG_ShapeParams(bpy.types.PropertyGroup):
    segments: IntProperty(name="Segments", default=16, min=8, max=64)

    # ---- Ball ----
    ball_shape: EnumProperty(name="Ball Shape", default='SPHERE', items=(
        ('SPHERE', "Sphere", ""),
        ('CYLINDER', "Cylinder", ""),
        ('CUBE', "Cube", ""),
    ))
    ball_radius: FloatProperty(name="Radius", default=1.0, min=0.01, unit='LENGTH')
    use_ball_top_scale: BoolProperty(name="Scale Top XY", default=False)
    ball_top_scale: FloatProperty(name="Top Scale", default=1.0, min=0.1, max=3.0)
    use_ball_bottom_scale: BoolProperty(name="Scale Bottom XY", default=False)
    ball_bottom_scale: FloatProperty(name="Bottom Scale", default=1.0, min=0.1, max=3.0)

    # ---- Stem ----
    stem_shape: EnumProperty(name="Stem Shape", default='CYLINDER', items=(
        ('CYLINDER', "Cylinder", ""),
        ('SPHERE', "Sphere", "Ellipsoid stretched along the stem length"),
        ('FLAT_CYLINDER', "Flat Cylinder", "Cylinder with an elliptical cross-section"),
        ('CUBE', "Cube", "Square prism"),
    ))
    stem_radius: FloatProperty(name="Radius", default=0.5, min=0.01, unit='LENGTH')
    stem_length: FloatProperty(name="Length", default=4.0, min=0.1, unit='LENGTH')
    stem_z_offset: FloatProperty(name="Z Offset", default=0.0, unit='LENGTH',
                                 description="Height of the stem top, measured from the ball center")
    stem_flat_ratio: FloatProperty(name="Flatness", default=0.5, min=0.05, max=1.0,
                                   description="Flat Cylinder: Y thickness as a ratio of X")
    use_stem_top_scale: BoolProperty(name="Scale Top XY", default=False)
    stem_top_scale: FloatProperty(name="Top Scale", default=1.0, min=0.1, max=3.0)
    use_stem_bottom_scale: BoolProperty(name="Scale Bottom XY", default=False)
    stem_bottom_scale: FloatProperty(name="Bottom Scale", default=1.0, min=0.1, max=3.0)

    # ---- Clearance ----
    clearance: FloatProperty(
        name="Clearance", default=0.1, min=0.0, soft_max=2.0, precision=3, step=0.1,
        unit='LENGTH',
        description="Added to the cutter size on each axis (added to the diameter, "
                    "so the gap on each side is half of this)")

    # ---- Cutout ----
    cutout_shape: EnumProperty(name="Cutout Shape", default='BOX', items=(
        ('BOX', "Box", ""),
        ('CYLINDER', "Cylinder", "Cylinder along the Y axis"),
    ))
    cutout_sx: FloatProperty(name="X", default=2.0, min=0.01, unit='LENGTH')
    cutout_sy: FloatProperty(name="Y", default=0.6, min=0.01, unit='LENGTH')
    cutout_sz: FloatProperty(name="Z", default=0.6, min=0.01, unit='LENGTH')

    # ---- Entry (opening the ball is pushed through when assembling) ----
    entry_shape: EnumProperty(name="Entry Shape", default='CONE', items=(
        ('CONE', "Cone", "Narrow neck at the ball, widening toward the surface (easy to push in)"),
        ('CYLINDER', "Cylinder", "Straight opening with the neck size all the way"),
    ))
    entry_neck: FloatProperty(name="Neck", default=0.9, min=0.1, max=1.5, precision=3, step=1,
                              description="Narrowest opening as a ratio of the ball diameter. "
                                          "Below 1.0 the ball snaps in and stays (snap fit)")
    entry_mouth: FloatProperty(name="Mouth", default=1.3, min=0.1, max=3.0, precision=3, step=1,
                               description="Cone: opening at the outer end, as a ratio of the ball diameter")
    entry_length: FloatProperty(name="Length", default=3.0, min=0.01, unit='LENGTH',
                                description="Length from the ball center outward. Must reach the target surface")

    # ---- Double joint: child ball (its own size, cutout and entry) ----
    child_ball_shape: EnumProperty(name="Ball Shape", default='SPHERE', items=(
        ('SPHERE', "Sphere", ""),
        ('CYLINDER', "Cylinder", ""),
        ('CUBE', "Cube", ""),
    ))
    child_ball_radius: FloatProperty(name="Radius", default=1.0, min=0.01, unit='LENGTH')
    child_use_ball_top_scale: BoolProperty(name="Scale Top XY", default=False)
    child_ball_top_scale: FloatProperty(name="Top Scale", default=1.0, min=0.1, max=3.0)
    child_use_ball_bottom_scale: BoolProperty(name="Scale Bottom XY", default=False)
    child_ball_bottom_scale: FloatProperty(name="Bottom Scale", default=1.0, min=0.1, max=3.0)
    child_cutout_shape: EnumProperty(name="Cutout Shape", default='BOX', items=(
        ('BOX', "Box", ""),
        ('CYLINDER', "Cylinder", "Cylinder along the Y axis"),
    ))
    child_cutout_sx: FloatProperty(name="X", default=2.0, min=0.01, unit='LENGTH')
    child_cutout_sy: FloatProperty(name="Y", default=0.6, min=0.01, unit='LENGTH')
    child_cutout_sz: FloatProperty(name="Z", default=0.6, min=0.01, unit='LENGTH')
    child_entry_shape: EnumProperty(name="Entry Shape", default='CONE', items=(
        ('CONE', "Cone", "Narrow neck at the ball, widening toward the surface (easy to push in)"),
        ('CYLINDER', "Cylinder", "Straight opening with the neck size all the way"),
    ))
    child_entry_neck: FloatProperty(name="Neck", default=0.9, min=0.1, max=1.5, precision=3, step=1,
                                    description="Narrowest opening as a ratio of the ball diameter. "
                                                "Below 1.0 the ball snaps in and stays (snap fit)")
    child_entry_mouth: FloatProperty(name="Mouth", default=1.3, min=0.1, max=3.0, precision=3, step=1,
                                     description="Cone: opening at the outer end, as a ratio of the ball diameter")
    child_entry_length: FloatProperty(name="Length", default=3.0, min=0.01, unit='LENGTH',
                                      description="Length from the ball center outward. Must reach the target surface")
    child_distance: FloatProperty(name="Distance", default=3.0, min=0.01, unit='LENGTH',
                                  description="Distance from the parent ball to the child ball for a new joint")

    def copy_from(self, other):
        for key in self.bl_rna.properties.keys():
            if key not in _SKIP:
                setattr(self, key, getattr(other, key))

    def signature(self):
        """All values as one string. Compared with the values of the last build to detect
        changes that have not been applied yet."""
        parts = []
        for key in self.bl_rna.properties.keys():
            if key in _SKIP or key == "child_distance":   # used only when generating
                continue
            v = getattr(self, key)
            parts.append(f"{key}={round(v, 6) if isinstance(v, float) else v}")
        return ";".join(parts)

    def reset(self):
        for key in self.bl_rna.properties.keys():
            if key not in _SKIP:
                self.property_unset(key)


# ---- live distance of the child ball (shared by number input and G move) ----
def _get_distance(self):
    child = core.part(self.index, 'CHILD_BALL')
    return child.location.length if child is not None else 0.0


def _set_distance(self, value):
    child = core.part(self.index, 'CHILD_BALL')
    if child is None:
        return
    d = Vector(child.location)
    if d.length < 1e-6:
        d = Vector((0.0, 0.0, -1.0))
    child.location = d.normalized() * value


class BJG_JointData(bpy.types.PropertyGroup):
    """Stored on a joint's collection. Shape values belong to this joint only."""
    index: IntProperty(default=0)
    joint_type: EnumProperty(name="Joint Type", items=JOINT_TYPES, default='SINGLE')
    params: PointerProperty(type=BJG_ShapeParams)
    use_cutout: BoolProperty(name="Use Cutout", default=False, update=_on_cutout_toggle)
    has_cutout_matrix: BoolProperty(default=False)
    cutout_matrix: FloatVectorProperty(size=16)
    built_signature: StringProperty(default="")  # values used for the last build
    use_entry: BoolProperty(name="Use Entry", default=False, update=_on_entry_toggle)
    has_entry_matrix: BoolProperty(default=False)
    entry_matrix: FloatVectorProperty(size=16)
    use_child_cutout: BoolProperty(name="Use Child Cutout", default=False, update=_on_child_cutout_toggle)
    has_child_cutout_matrix: BoolProperty(default=False)
    child_cutout_matrix: FloatVectorProperty(size=16)
    use_child_entry: BoolProperty(name="Use Child Entry", default=False, update=_on_child_entry_toggle)
    has_child_entry_matrix: BoolProperty(default=False)
    child_entry_matrix: FloatVectorProperty(size=16)
    distance: FloatProperty(name="Distance", get=_get_distance, set=_set_distance, min=0.01, unit='LENGTH',
                            description="Distance from the parent ball to the child ball. "
                                        "Also changes when you move the child ball with G")


class BJG_SceneSettings(bpy.types.PropertyGroup):
    template: PointerProperty(type=BJG_ShapeParams)  # shown when no joint is being edited
    edited_joint: IntProperty(name="Edited Joint", default=0, min=0, max=MAX_JOINTS)
    new_joint_type: EnumProperty(name="New Joint", items=JOINT_TYPES, default='SINGLE',
                                 description="Type of the next generated joint")
    show_preview: BoolProperty(name="Show Socket Preview", default=True, update=_on_preview_toggle,
                               description="Show or hide the cut previews on targets and the cutter objects")


class BJG_AddonPreferences(bpy.types.AddonPreferences):
    bl_idname = __package__

    show_generate_hint: BoolProperty(
        name="Show hint after generating", default=True,
        description="Show a short hint about Update Preview right after generating a joint")

    def draw(self, context):
        layout = self.layout
        layout.prop(self, "show_generate_hint")
        layout.separator()
        layout.label(text="Shortcut (3D View, Object Mode):")
        _draw_shortcut(context, layout)


def _draw_shortcut(context, layout):
    """Show the Update Preview key so it can be changed here (changes are kept in the user keymap)."""
    import rna_keymap_ui
    kc = context.window_manager.keyconfigs.user
    km = kc.keymaps.get("3D View Generic") if kc is not None else None
    items = [k for k in km.keymap_items if k.idname == "bjg.rebuild_preview"] if km else []
    if not items:
        layout.label(text="Update Preview: shortcut not found (restart Blender)", icon='ERROR')
        return
    for kmi in items:
        rna_keymap_ui.draw_kmi([], kc, km, kmi, layout, 0)


def addon_prefs(context):
    """Add-on preferences, or None when the add-on is not enabled as an add-on (e.g. in tests)."""
    addon = context.preferences.addons.get(__package__)
    return addon.preferences if addon is not None else None


classes = (BJG_ShapeParams, BJG_JointData, BJG_SceneSettings, BJG_AddonPreferences)


def register():
    bpy.types.Scene.bjg = PointerProperty(type=BJG_SceneSettings)
    bpy.types.Collection.bjg = PointerProperty(type=BJG_JointData)


def unregister():
    del bpy.types.Collection.bjg
    del bpy.types.Scene.bjg
