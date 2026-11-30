# Ball Joint Maker

A Blender extension that generates ball joints (a ball plus a stem, or a double joint with two balls and a link) and cuts matching sockets into other meshes. Sockets are previewed with Boolean modifiers first and applied only when you finalize them.

Designed for printable figures, models and mechanical parts that need a ball joint with a defined clearance.

## Features

- Generates a ball joint at the selected object or the 3D cursor. Ball: sphere, cylinder or cube. Stem: cylinder, ellipsoid, flat cylinder or square prism.
- Double joints: a parent ball and a child ball joined by a link, each ball with its own size, cutout, entry and target. Move the child ball with **G**; the link follows.
- Previews the socket on any number of target meshes, non-destructively.
- Clearance is added to the cutter size, so the socket is always slightly larger than the ball.
- Optional cutout per joint, for example a slot that lets the stem swing.
- Optional entry per joint: a cone or cylinder opening the ball is pushed through when assembling. A neck smaller than the ball gives a snap fit.
- Each joint keeps its own shape values. Editing one joint never changes another.
- Update Preview rebuilds only the mesh data. Position, rotation and target previews are kept.
- Scaling a ball, the stem or the link with **S** updates its values.
- Finalize keeps a hidden backup copy of each target.

## Requirements

- Blender 4.2 or later
- Automated tests pass on Blender 4.2.23 LTS, 5.0.1 and 5.1.0

## Installation

1. Download `ball_joint_maker-<version>.zip` from the Releases page. Do not unzip it.
2. In Blender, go to **Edit › Preferences › Get Extensions**.
3. Open the **⌄** menu at the top right and choose **Install from Disk…**.
4. Select the zip file.

The panel appears in the 3D Viewport sidebar (press **N**) under the **Joint Maker** tab.

## Quick start

1. **1) Joints:** Click **Generate Joint**. A ball and stem are created at the selected object (or the 3D cursor), and the new joint becomes the edited joint.
2. **2) Shape:** Adjust the values, then click **Update Preview** in the panel header (or press **Ctrl+Shift+U** with the mouse over the 3D View or sidebar). The button turns red while changes are not applied.
3. Move and rotate the ball to place the joint. Rotate the stem to change its direction; it pivots around the ball center.
4. **3) Target:** Select the mesh that should receive the socket, then click **Preview Socket on Target**.
5. **4) Apply:** Click **Finalize** to cut the socket into the target and remove the cutters. Optionally, click **Apply Stem** to merge the stem into the ball.

## Double joints

A double joint is one printed piece with a ball at each end (parent ball, link, child ball). Each ball sits in its own target, for example the parent ball in the torso and the child ball in the upper arm.

1. In **1) Joints**, set **New joint** to **Double** and click **Generate Double Joint**. The child ball is created below the parent ball at the Distance shown.
2. Move the child ball with **G** to set its direction and distance. The link follows it. You can also type the **Distance** in the Link sub-panel.
3. Set the sizes: **Ball** (parent) and **Child Ball** have separate values; the **Link** uses the stem shapes. Press **Update Preview** to rebuild.
4. In **3) Target**, select the parent's target and click **Parent Socket on Target**; select the child's target and click **Child Socket on Target**.
5. **Cutout / Entry** belong to the parent ball, **Child Cutout / Child Entry** to the child ball. A new entry points along the link.
6. **Apply Link** merges the link and the child ball into the parent ball (one object). **Finalize** cuts both targets.

Moving the child ball only stretches the link; Update Preview rebuilds it at its new length. **Preview Sockets of All Single Joints** skips double joints, because each of their balls needs its own target.

## Panel reference

### 1) Joints

| Control | What it does |
| --- | --- |
| J001 – J006 | Choose the joint to edit. Buttons for joints that do not exist are greyed out. Selecting any part of a joint in the viewport also makes it the edited joint. |
| Editing box | Shows the joint's status (*editing*, *stem applied*, *finalized*) and the targets that preview its socket. |
| Select: Ball / Stem / Cutout / Entry | Select that part of the edited joint. Useful because the stem sits inside the ball. Double joints show Parent, Child and Link rows. |
| New joint: Single / Double | Type of the next generated joint. |
| Generate Joint | Creates a new joint from the values currently shown. |

### 2) Shape

The header shows **Update Preview → J00x**. It rebuilds the edited joint from its values and turns red when the values changed since the last update.

The panel shows which values you are editing:

- **J00x values** – the values of the edited joint.
- **Values for the next new joint** – shown when no joint is being edited.

| Sub-panel | Values |
| --- | --- |
| (top) | Segments, plus a reset button that restores the defaults |
| Ball | Shape (Sphere / Cylinder / Cube) and radius. Cylinder and Cube can scale the top or bottom face in XY. |
| Child Ball | Double joints only. The child ball's own shape and radius. |
| Stem / Link | Shape (Cylinder / Sphere / Flat Cylinder / Cube), radius and length (double joint: Distance instead of length). Flat Cylinder also has Flatness. Cylinder, Cube and Flat Cylinder can scale the top or bottom face. |
| Clearance | Added to the cutter size on each axis. This is added to the **diameter**, so the gap on each side is half the value. |
| Cutout | The checkbox in the header turns the cutout on or off for the edited joint. Shape (Box, or Cylinder along Y) and size X / Y / Z. |
| Entry | The checkbox in the header turns the entry on or off. Shape (Cone or Cylinder), Neck and Mouth (ratios of the ball diameter) and Length (from the ball center). |
| Child Cutout / Child Entry | Double joints only. The same, for the child ball. |

When you turn a cutout on, it is created at the ball center and selected, so you can move and rotate it right away. If you turn it off and on again, it returns to its last position.

### Entry (assembling a printed joint)

A socket cut into a solid part fully encloses the ball, so a printed ball could not be put in. The entry adds an opening for that:

- It starts at the ball center and points along the stem. Rotate it with **R** to aim it anywhere.
- **Neck** is the narrowest opening, as a ratio of the ball diameter, measured where the entry leaves the ball cavity. Below 1.0 the ball has to be pushed through and then stays in (snap fit); 0.85 – 0.95 is a typical range, depending on the material.
- **Cone** widens from the neck to the **Mouth** at the outer end, which makes pushing the ball in easier. **Cylinder** keeps the neck size all the way.
- **Length** must reach past the surface of the target.

### 3) Target

| Control | What it does |
| --- | --- |
| Preview Socket on Target | Adds the edited joint's socket (and cutout / entry) to the selected meshes as Boolean modifiers. |
| Parent / Child Socket on Target | Double joints: the parent ball's or the child ball's socket. |
| Preview Sockets of All Single Joints | Does the same for every single joint. |
| Show Socket Preview | Hides or shows all socket previews and cutter objects. Turn it off if the viewport becomes slow. |

### 4) Apply

| Control | What it does | Afterwards |
| --- | --- | --- |
| Apply Stem / Apply Link | Merges the stem (double joint: link and child ball) into the ball and deletes them. Asks for confirmation. | The joint's shape can no longer be updated. |
| Finalize | Applies the previewed sockets to all targets of the edited joint and deletes its cutters and cutout. Asks for confirmation. | The socket can no longer be moved or resized. |
| Finalize All Joints | Finalizes every joint that has a target. | Same as above |

Before a target is finalized for the first time, a hidden copy without modifiers is kept as `<name>_preFinalize`. Other modifiers on the target are left untouched.

## How values work

- Each joint stores its own shape values on its collection (`BJG_Joint001` and so on).
- A new joint copies the values shown on screen when it is created. After that it is independent.
- Changing values does not change the mesh until you click **Update Preview**.
- Position and rotation are not part of the values; they belong to the objects. The double joint's Distance is read from the child ball's position.
- Scaling with **S**: when you confirm the scale, the ball radius (or the stem / link radius, and the stem length) is multiplied by it, the scale returns to 1 and the joint is rebuilt.

## Objects created

| Object | Role |
| --- | --- |
| `BJG_Ball###` | The ball (the part you keep) |
| `BJG_Stem###` | The stem, a child of the ball, merged by a Union modifier |
| `BJG_BallCutter###`, `BJG_StemCutter###` | Cutters: ball and stem enlarged by the clearance |
| `BJG_Cutout###` | Optional cutout, a child of the ball |
| `BJG_Entry###` | Optional entry, a child of the ball |
| `BJG_ChildBall###`, `BJG_ChildBallCutter###` | Double joints: the child ball and its cutter (the stem object is the link) |
| `BJG_ChildCutout###`, `BJG_ChildEntry###` | Double joints: the child's cutout / entry, children of the child ball cutter |

All parts are stored in the `BJG_Joints › BJG_Joint###` collections. Helper parts are drawn as wireframes and excluded from renders.

Each target gets one modifier per joint, `BJG_Socket_J###` (child side: `BJG_Socket_J###_Child`). The cutout and the entry are merged into the ball cutter first.

Parts are tracked by tags, not names, so renaming them is safe. To delete a joint completely, delete all of its parts. Its number is reused by the next joint you generate.

## Preferences

In **Edit › Preferences › Add-ons › Ball Joint Maker**:

- **Shortcut** – the Update Preview key (default Ctrl+Shift+U, Object Mode). Click it to assign another key.
- **Show hint after generating** – shows a short hint about Update Preview after each Generate Joint. The hint dialog also has a "Don't show this again" checkbox.

## Notes and limitations

- Up to 6 joints per scene.
- Works in Object Mode only.
- Sockets use the Exact Boolean solver. It is accurate but can be slow on dense meshes.
- Targets with shape keys cannot be finalized.

## Building from source

The extension is the `ball_joint_maker` folder. Either zip its contents (with `blender_manifest.toml` at the top of the zip), or use Blender's build command:

```
blender --command extension build --source-dir ball_joint_maker
```

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).

## Changelog

### 3.0.0
- New: double ball joints (parent ball + link + child ball) with separate ball sizes, cutouts, entries and targets. The child ball is placed with G or by Distance; the link follows it.
- New: scaling a ball, the stem or the link with S updates its values.
- Fixed: some shape combinations (for example a square stem with an entry at 12 or 16 segments) could give a broken target. The ball and the entry are now tessellated so their edges never line up with the stem.

### 2.3.1
- New: Ctrl+Shift+U runs Update Preview (3D View and sidebar, Object Mode). The key can be changed in the add-on preferences.

### 2.3.0
- New: Entry (cone or cylinder opening with snap-fit neck) so printed balls can be assembled.
- Fixed: with a cutout, the target result could be broken (non-manifold). The cutout and entry are now merged into the ball cutter, so each target gets a single Boolean.
- Added the repository link to the extension info.

### 2.2.0
- The interface is now in English.

### 2.1.1
- Update Preview moved to the Shape panel header; it turns red when changes are not applied.
- Shape values are grouped into Ball, Stem, Clearance and Cutout sub-panels.
- A hint is shown after generating a joint; it can be turned off.

### 2.1.0
- Each joint now has its own values. Removed shared/local values and joint scope checkboxes.
- Added an "edited joint" that follows the selection.
- Buttons show the joint they act on.

### 2.0.0
- Complete rewrite. Update Preview replaces mesh data only, so transforms are preserved.
