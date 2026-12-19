# SurfStudio-HammerMod

**2.1.0-beta.1 · Windows x64 · Stock Counter-Strike 2 Hammer**

Edit a ramp in Hammer, press **Ctrl+S**, and check the updated player clips in SurfStudio. The companion reads saved VMAPs and writes ordinary prefab files. It runs separately from Hammer and uses no process injection, keyboard hooks or clipboard monitoring.

## Start here

[Download the Windows beta](https://github.com/Hsschief/SurfStudio-HammerMod/releases/download/v2.1.0-beta.1/SurfStudio-HammerMod-2.1.0-beta.1-Windows-x64.zip) · [Create a ramp](#create-a-ramp) · [Edit and clip an existing ramp](#edit-and-clip-an-existing-ramp) · [Choose an output](#choose-an-output)

1. Install **CS2 Workshop Tools**, create an addon and open it in Hammer.
2. Extract the entire Windows ZIP to a writable folder and run **SurfStudio-HammerMod.exe**. Python and NumPy are included.
3. Confirm the CS2 installation and choose **the same addon you opened in Hammer**. Click **Use this addon**. If detection fails, browse to the Counter-Strike Global Offensive folder containing `content` and `game`. You can change this later under **Setup**.

![First-run setup with the CS2 folder and example addon selected](docs/images/setup.jpg)

The screenshots use `surf_lab`. Substitute your own addon. Click any screenshot to enlarge it.

## Create a ramp

### 1. Shape a 90° left turn

Choose **left_90** in the top-left preset menu. If you already have a link running, click **Show generator** first. Drag in the preview to orbit the ramp and follow the **IN** and **OUT** markers to check travel direction.

![Curve generator showing a 90-degree left turn, high edge on the right and 13 riding planes](docs/images/curve.jpg)

| Control | Example | What to adjust |
| --- | --- | --- |
| High edge / Bank angle | Right / 53.13° | Choose which edge sits higher and how steeply the ramp banks across its width. |
| Horizontal run | 256 HU | Set the horizontal distance between the low and high edges. |
| Total drop | 0 HU | Increase this to lower the exit relative to the entrance. |
| Radius / Sweep | 1,536 HU / 90° | A larger radius widens the turn. Sweep sets the change in heading. |
| Divisions / Entry / exit | 12 / 256 HU | Adjust how finely the curve turns and how much straight travel to leave at each end. |

HU means Hammer units. For a straight bank, choose **straight** and set **Length** instead of the curve controls.

### 2. Check the collision and place the prefab

1. Toggle **Clips**. The green preview shows the riding clips. This switch only changes the preview. The exported ramp includes collision either way.
2. Set **Prefab filename** to a short name such as `surf_left_90`. Use lowercase letters, numbers and underscores, starting with a letter. Confirm **Target addon**, then click **Create Hammer prefab**.
3. In Hammer, open the **Asset Browser**, search for the saved name and drag the prefab into your map. Keep its scale at **1**. **Open in Hammer** opens the source file separately if you want to inspect it.
4. To change the shape later, use **Load recipe…** and choose the JSON from the `recipes` folder beside the executable. Export again and place the new version. Check the saved filename because SurfStudio adds a suffix when a name is taken.

![Clips enabled on the same turn, showing green riding panels and the Create Hammer prefab button](docs/images/curve-clips.jpg)

The prefab is saved under `content/csgo_addons/<addon>/maps/prefabs/hammer_banks/`. For automatic clip updates after mesh edits in Hammer, create a link using the next tutorial.

## Edit and clip an existing ramp

### 1. Pick the visible mesh

**Practice on the example** by clicking **Create example**. SurfStudio writes a wedge and a separate block to `ss_example.vmap`, then opens the inspector with the wedge selected. This is an editing exercise with no playable route.

**For your own map**, back it up first. In Hammer’s **Objects** mode, select the visible world meshes of one connected bank. You can save them as an object selection set named `SurfStudio` with **Ctrl+R**. Save the VMAP with **Ctrl+S**, then choose **Edit / clip existing…** in SurfStudio and open that file.

- A saved `SurfStudio` set preselects supported meshes. Otherwise, Ctrl-click the rows belonging to the bank. Double-click a prefab reference to inspect its source.
- Check the filename and mesh IDs. **Latest saved VMAP** uses modification time and can pick another file.
- Review the face count, inclination, warp and seam warnings. In this example, mesh **73** has one riding face at **53.13°**, zero warp and two proposed clip meshes. Your IDs may differ.

![Existing ramps inspector showing mesh 73 selected, zero warp and the Link map copy button along the bottom](docs/images/inspector.jpg)

### 2. Link a copy of the map

1. Check **Output name** and click **Link map copy**. This keeps the surrounding level and disables collision on the selected visual meshes in the copy. The original stays intact.
2. If prompted about overlapping clips, retire only IDs you recognize as old collision for this ramp. A blank answer keeps them all. The bounds check can include unrelated objects and miss clips inside groups, models or prefabs. Inspect for duplicate collision before compiling.
3. Click **Open in Hammer** or use Hammer’s **File → Open**. Confirm the title shows the linked copy, here `ss_example_edit.vmap`. Leave SurfStudio running and check for **Watching**.

> **Edit the visible mesh in the linked copy.** SurfStudio manages the separate `_clips.vmap` prefab. Leave that prefab at world origin with zero rotation and unit scale.

### 3. Raise the top edge in Hammer

1. In **Auto Vis Groups**, uncheck **Player Clip** to reveal the orange example wedge.
2. Press **2** for **Edges**. In the **Side** view, click the long upper edge. Look for a yellow line with red endpoints. **Ctrl+Shift+A** frames the selection in all views on the tested setup.
3. Keep the pointer in the Side view and press **↑** once to nudge the ridge upward. Confirm that only the top edge moved, then press **Ctrl+S**.

![Hammer in Edges mode with Player Clip hidden and the wedge's upper edge selected in yellow in the Side view](docs/images/hammer-edge.jpg)

### 4. Verify the rebuild

Wait for **Updated** at the bottom of SurfStudio. In **Linked save**, toggle **Clips** to compare the saved mesh with its generated collision. Read the measurements **beneath the preview**. The disabled fields on the left still belong to the generator.

| Example measurement | Before | After a 1 HU lift |
| --- | ---: | ---: |
| Vertical span | 341.33 HU | 342.33 HU |
| Riding face inclination | 53.130° | 53.211° |

![Linked save reporting 53.211 degrees, 342.33 HU vertical span and two updated clip meshes](docs/images/linked-save.jpg)

Turn **Player Clip** back on in Hammer. The red overlay should cover the riding surface. Look along the seams and both ends for gaps, exposed edges or duplicate clips. Compile and test the ramp in CS2 before publishing.

![Hammer with Player Clip enabled again, showing the red collision overlay and two player clips in Auto Vis Groups](docs/images/hammer-clips.jpg)

**Still seeing the old shape?** Save all pending edits before using **File Reload** (**Ctrl+Shift+F12** on the tested setup) or reopening the map. The optional **Request Open in Hammer after each rebuild** sends a local `open_asset` request. It may switch tabs and Hammer can still cache the previous prefab.

To continue another day, choose **Resume link…** and select the linked visual VMAP. Keep its matching `.surf.json` and clip prefab in place.

## Choose an output

| Action | Result |
| --- | --- |
| Link map copy | Separate map containing the rest of the level, tracked meshes with physics disabled, a tracking JSON file and a clip prefab |
| Link ramp | Only the chosen meshes and their linked clip prefab |
| Save clipped copy | Standalone prefab with the selected visual meshes, UVs and clips |
| Clips only | Collision at the source coordinates. Disable original visual collision and remove duplicates yourself |
| Reshape in editor | Fits supported straight or circular paths to a new shell. Review orientation, first material and new UVs before exporting |

## Files and recovery

- Full map copies live under `content/csgo_addons/<addon>/maps`. Keep the matching `.surf.json` file and the prefab under `maps/prefabs/surfstudio`. Linked ramps live in that prefab directory. Keep these files together when sharing a level.
- A single link can run at a time. Closing the app stops updates. Generated files end in `_clips.vmap`. Previous versions go into `surf_backups` beside them. External edits can pause the watcher. **Resume link** deliberately regenerates clips, so save any manual changes separately first.
- Replacing, splitting or merging a tracked mesh can change its identity. If the link stops, inspect the warning and restore the original mesh or create a new link from the revised selection. Large maps may take longer to parse.
- Settings are stored in `%LOCALAPPDATA%/SurfStudio-HammerMod/settings.json`. The optional `CS2_ROOT` environment variable selects an installation. The app uses localhost port 29000 only for Open in Hammer. It has no telemetry.

## Beta limits

Exact clipping supports one connected strip of up to 512 riding faces, with upward inclinations from 40° to below 85°. It merges coplanar splits, including matching T-junctions. Repair gaps, holes, branches and warps over 0.02 HU in Hammer. Bake subdivisions and unsupported transforms first. Split bend reversals. Parametric reshape requires regular panels and consistent geometry.

**Outside turns remain experimental.** The exit cover extends 32 HU at the low edge and 20 HU at the high edge. Check release direction on level curves. Watch for kicks or speed loss. Test low, middle and high lines at course speed in CS2. A matching preview alone cannot establish smooth in-game movement.

SurfStudio reads saved files only. There is no docked Hammer panel or access to unsaved selections. The Windows build is unsigned. See [release notes](RELEASE.md) for test coverage, limitations and reporting guidance.

## Development and license

See [BUILD.txt](BUILD.txt) for source setup and packaging. SurfStudio code is © 2026 SurfStudio contributors, distributed under [GNU GPL version 3 only](LICENSE) without warranty. Third-party components retain their own [notices](THIRD_PARTY.md). This independent project is unaffiliated with Valve.
