# ui.py - Sidebar (N panel) > Joint Maker
#
# Workflow: 1) pick or create a joint -> 2) set the shape, Update Preview
#           -> 3) preview the socket on a target -> 4) apply
# Buttons show the joint they act on and are greyed out when there is nothing to act on.
# Update Preview sits in the "2) Shape" header and turns red while changes are not applied.

import bpy

from . import booleans, core, joint


def _taper_rows(col, p, prefix):
    col.prop(p, f"use_{prefix}_top_scale")
    if getattr(p, f"use_{prefix}_top_scale"):
        col.prop(p, f"{prefix}_top_scale")
    col.prop(p, f"use_{prefix}_bottom_scale")
    if getattr(p, f"use_{prefix}_bottom_scale"):
        col.prop(p, f"{prefix}_bottom_scale")


def _select_row(layout, edited, title, parts):
    row = layout.row(align=True)
    row.label(text=title)
    for role, text in parts:
        sub = row.row(align=True)
        sub.enabled = core.part(edited, role) is not None
        sub.operator("bjg.select_part", text=text).which = role


def _double(context):
    return joint.displayed_type(context.scene) == 'DOUBLE'


def _arrow(idx):
    return f" → {core.joint_label(idx)}" if idx else ""


class BJG_PT_main(bpy.types.Panel):
    bl_label = "Joint Maker"
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Joint Maker"

    def draw(self, context):
        existing = core.existing_indices()
        self.layout.label(text=f"Joints {len(existing)} / {core.MAX_JOINTS}", icon='INFO')


class _Section:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Joint Maker"
    bl_parent_id = "BJG_PT_main"


# ------------------------------------------------------------
# 1) Joints
# ------------------------------------------------------------
class BJG_PT_joints(_Section, bpy.types.Panel):
    bl_label = "1) Joints"

    def draw(self, context):
        layout = self.layout
        existing = set(core.existing_indices())
        edited = joint.edited_index(context.scene)

        col = layout.column(align=True)
        row = None
        for i in range(1, core.MAX_JOINTS + 1):
            if (i - 1) % 3 == 0:
                row = col.row(align=True)
            cell = row.row(align=True)
            cell.enabled = i in existing
            cell.operator("bjg.edit_joint", text=core.joint_label(i), depress=(i == edited)).index = i

        if edited:
            state, targets = joint.joint_state(edited)
            box = layout.box()
            box.label(text=f"Editing: {core.joint_label(edited)} ({state})", icon='OBJECT_DATA')
            box.label(text=f"Socket preview on: {targets}")
            if joint.is_double(edited):
                _select_row(box, edited, "Parent:", (('BALL', "Ball"), ('CUTOUT', "Cutout"), ('ENTRY', "Entry")))
                _select_row(box, edited, "Child:", (('CHILD_BALL', "Ball"), ('CHILD_CUTOUT', "Cutout"),
                                                     ('CHILD_ENTRY', "Entry")))
                _select_row(box, edited, "", (('STEM', "Link"),))
            else:
                _select_row(box, edited, "Select:", (('BALL', "Ball"), ('STEM', "Stem"),
                                                     ('CUTOUT', "Cutout"), ('ENTRY', "Entry")))
        else:
            layout.label(text="No joint is being edited", icon='INFO')

        row = layout.row(align=True)
        row.label(text="New joint:")
        row.prop(context.scene.bjg, "new_joint_type", expand=True)
        big = layout.row()
        big.scale_y = 1.3
        double = context.scene.bjg.new_joint_type == 'DOUBLE'
        big.operator("bjg.generate", text="Generate Double Joint" if double else "Generate Joint",
                     icon='MESH_UVSPHERE')


# ------------------------------------------------------------
# 2) Shape (Update Preview in the header, values in sub-panels)
# ------------------------------------------------------------
class BJG_PT_shape(_Section, bpy.types.Panel):
    bl_label = "2) Shape"

    def draw_header_preset(self, context):
        edited = joint.edited_index(context.scene)
        row = self.layout.row(align=True)
        row.enabled = edited is not None and core.part(edited, 'STEM') is not None
        row.alert = edited is not None and joint.is_stale(edited)
        row.operator("bjg.rebuild_preview", text="Update Preview" + _arrow(edited), icon='FILE_REFRESH')

    def draw(self, context):
        layout = self.layout
        scene = context.scene
        edited = joint.edited_index(scene)
        p = joint.displayed_params(scene)

        if edited is None:
            layout.label(text="Values for the next new joint", icon='ADD')
        elif core.part(edited, 'STEM') is None:
            layout.label(text=f"{core.joint_label(edited)}: stem applied (shape is locked)", icon='LOCKED')
        elif joint.is_stale(edited):
            warn = layout.row()
            warn.alert = True
            warn.label(text=f"{core.joint_label(edited)}: changes not applied - press Update Preview",
                       icon='ERROR')
        else:
            layout.label(text=f"{core.joint_label(edited)} values (up to date)", icon='CHECKMARK')

        if _double(context):
            layout.label(text="Double joint: parent ball + link + child ball", icon='LINKED')
        row = layout.row(align=True)
        row.prop(p, "segments")
        row.operator("bjg.reset_params", text="", icon='LOOP_BACK')


class _ShapeSub:
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = "Joint Maker"
    bl_parent_id = "BJG_PT_shape"


class BJG_PT_shape_ball(_ShapeSub, bpy.types.Panel):
    bl_label = "Ball"

    def draw_header(self, context):
        if _double(context):
            self.layout.label(text="Parent")

    def draw(self, context):
        p = joint.displayed_params(context.scene)
        col = self.layout.column(align=True)
        col.prop(p, "ball_shape", text="")
        col.prop(p, "ball_radius")
        if p.ball_shape in {'CYLINDER', 'CUBE'}:
            _taper_rows(col, p, "ball")


class BJG_PT_shape_child_ball(_ShapeSub, bpy.types.Panel):
    bl_label = "Child Ball"

    @classmethod
    def poll(cls, context):
        return _double(context)

    def draw(self, context):
        p = joint.displayed_params(context.scene)
        col = self.layout.column(align=True)
        col.prop(p, "child_ball_shape", text="")
        col.prop(p, "child_ball_radius")
        if p.child_ball_shape in {'CYLINDER', 'CUBE'}:
            col.prop(p, "child_use_ball_top_scale")
            if p.child_use_ball_top_scale:
                col.prop(p, "child_ball_top_scale")
            col.prop(p, "child_use_ball_bottom_scale")
            if p.child_use_ball_bottom_scale:
                col.prop(p, "child_ball_bottom_scale")


class BJG_PT_shape_stem(_ShapeSub, bpy.types.Panel):
    bl_label = ""   # the header shows "Stem" or "Link"

    def draw_header(self, context):
        self.layout.label(text="Link" if _double(context) else "Stem")

    def draw(self, context):
        scene = context.scene
        p = joint.displayed_params(scene)
        double = _double(context)
        col = self.layout.column(align=True)
        col.prop(p, "stem_shape", text="")
        col.prop(p, "stem_radius")
        if double:
            edited = joint.edited_index(scene)
            if edited is not None and core.part(edited, 'CHILD_BALL') is not None:
                col.prop(joint.joint_data(edited), "distance")   # live: same as moving with G
            elif edited is None:
                col.prop(p, "child_distance")
        else:
            col.prop(p, "stem_length")
        if p.stem_shape == 'FLAT_CYLINDER':
            col.prop(p, "stem_flat_ratio")
        if p.stem_shape in {'CYLINDER', 'CUBE', 'FLAT_CYLINDER'}:
            _taper_rows(col, p, "stem")
            if double:
                col.label(text="Top = parent end, Bottom = child end")
        if double:
            info = self.layout.column(align=True)
            info.label(text="Move the child ball with G to aim it", icon='INFO')


class BJG_PT_shape_clearance(_ShapeSub, bpy.types.Panel):
    bl_label = "Clearance"

    def draw(self, context):
        p = joint.displayed_params(context.scene)
        self.layout.prop(p, "clearance", text="Added to Diameter")


class _ExtraPanel(_ShapeSub):
    """Cutout / entry panel. `child` panels show the child ball's values (double joints only)."""
    bl_options = {'DEFAULT_CLOSED'}
    kind = 'CUTOUT'   # or 'ENTRY'
    child = False

    @classmethod
    def poll(cls, context):
        return _double(context) if cls.child else True

    @classmethod
    def flag(cls):
        return ("use_child_" if cls.child else "use_") + cls.kind.lower()

    def key(self, name):
        return ("child_" if self.child else "") + name

    def draw_header(self, context):
        edited = joint.edited_index(context.scene)
        if edited is not None:
            self.layout.prop(joint.joint_data(edited), self.flag(), text="")
        if not self.child and _double(context):
            self.layout.label(text="Parent")

    def draw(self, context):
        layout = self.layout
        edited = joint.edited_index(context.scene)
        p = joint.displayed_params(context.scene)
        what = "cutouts" if self.kind == 'CUTOUT' else "an entry"
        if edited is None:
            layout.label(text=f"Pick a joint to use {what}")
            return
        data = joint.joint_data(edited)
        on = getattr(data, self.flag())
        col = layout.column(align=True)
        col.active = on
        k = self.key
        if self.kind == 'CUTOUT':
            col.prop(p, k("cutout_shape"), text="")
            col.prop(p, k("cutout_sx"))
            col.prop(p, k("cutout_sy"))
            col.prop(p, k("cutout_sz"))
            return
        col.prop(p, k("entry_shape"), text="")
        col.prop(p, k("entry_neck"))
        if getattr(p, k("entry_shape")) == 'CONE':
            col.prop(p, k("entry_mouth"))
        col.prop(p, k("entry_length"))
        info = layout.column(align=True)
        info.active = on
        info.label(text="Neck below 1.0 = snap fit", icon='INFO')
        info.label(text="Rotate the entry with R to aim it")


class BJG_PT_shape_cutout(_ExtraPanel, bpy.types.Panel):
    bl_label = "Cutout"
    kind = 'CUTOUT'


class BJG_PT_shape_child_cutout(_ExtraPanel, bpy.types.Panel):
    bl_label = "Child Cutout"
    kind = 'CUTOUT'
    child = True


class BJG_PT_shape_entry(_ExtraPanel, bpy.types.Panel):
    bl_label = "Entry"
    kind = 'ENTRY'


class BJG_PT_shape_child_entry(_ExtraPanel, bpy.types.Panel):
    bl_label = "Child Entry"
    kind = 'ENTRY'
    child = True


# ------------------------------------------------------------
# 3) Target / 4) Apply
# ------------------------------------------------------------
class BJG_PT_target(_Section, bpy.types.Panel):
    bl_label = "3) Target"

    def draw(self, context):
        layout = self.layout
        edited = joint.edited_index(context.scene)
        has_target = any(booleans.is_target(o) for o in context.selected_objects)
        if not has_target:
            layout.label(text="Select the mesh(es) to cut", icon='INFO')

        if edited is not None and joint.is_double(edited):
            col = layout.column(align=True)
            col.enabled = has_target
            op = col.operator("bjg.apply_to_target", text="Parent Socket on Target" + _arrow(edited),
                              icon='MOD_BOOLEAN')
            op.side = 'PARENT'
            op = col.operator("bjg.apply_to_target", text="Child Socket on Target" + _arrow(edited),
                              icon='MOD_BOOLEAN')
            op.side = 'CHILD'
        else:
            row = layout.row()
            row.enabled = edited is not None and has_target
            row.operator("bjg.apply_to_target", text="Preview Socket on Target" + _arrow(edited),
                         icon='MOD_BOOLEAN')
        row = layout.row()
        row.enabled = has_target and bool(core.existing_indices())
        row.operator("bjg.apply_to_target", text="Preview Sockets of All Single Joints").all_joints = True
        layout.prop(context.scene.bjg, "show_preview")


class BJG_PT_finalize(_Section, bpy.types.Panel):
    bl_label = "4) Apply"

    def draw(self, context):
        layout = self.layout
        edited = joint.edited_index(context.scene)

        row = layout.row()
        row.enabled = edited is not None and core.part(edited, 'STEM') is not None
        label = "Apply Link" if edited is not None and joint.is_double(edited) else "Apply Stem"
        row.operator("bjg.confirm_male", text=label + _arrow(edited), icon='CHECKMARK')

        row = layout.row()
        row.enabled = edited is not None and bool(booleans.targets_using(edited))
        row.operator("bjg.finalize", text="Finalize" + _arrow(edited), icon='CHECKMARK')
        row = layout.row()
        row.enabled = any(booleans.targets_using(i) for i in core.existing_indices())
        row.operator("bjg.finalize", text="Finalize All Joints").all_joints = True


classes = (BJG_PT_main, BJG_PT_joints, BJG_PT_shape,
           BJG_PT_shape_ball, BJG_PT_shape_child_ball, BJG_PT_shape_stem, BJG_PT_shape_clearance,
           BJG_PT_shape_cutout, BJG_PT_shape_child_cutout, BJG_PT_shape_entry, BJG_PT_shape_child_entry,
           BJG_PT_target, BJG_PT_finalize)
