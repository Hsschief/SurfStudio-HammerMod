# SurfStudio-HammerMod

**2.1.0-beta.1 · Windows x64 · Stock Counter-Strike 2 Hammer**

Edit a ramp in Hammer, press **Ctrl+S**, and check the updated player clips in SurfStudio. The companion reads saved VMAPs and writes ordinary prefab files. It runs separately from Hammer and uses no process injection, keyboard hooks or clipboard monitoring.

## Start here

1. Install **CS2 Workshop Tools**, create an addon and open it in Hammer.
2. Download **SurfStudio-HammerMod-2.1.0-beta.1-Windows-x64.zip** from this repository’s Releases page. Extract the entire ZIP to a writable folder. The Windows build includes Python and NumPy.
3. Run **SurfStudio-HammerMod.exe**. Confirm the detected Steam library and select the same addon as Hammer. If needed, browse to the Counter-Strike Global Offensive directory containing `content` and `game`. **Setup** lets you change this later.
4. Choose **Create example** to make a wedge and a separate block in your addon. The inspector opens with the ramp selected. Choose **Link map copy** and **Open in Hammer**. If the local request fails, open the saved copy with Hammer’s File menu.

The example is an editing fixture. It has no playable course. SurfStudio builds it from your local installation and gives new files unique names.

## Try a change

Hide **Player Clip** under **Auto Vis Groups** so you can select the visible ramp. In Edge mode, raise its top edge and save the linked copy. Wait for **Updated**. The linked preview shows the saved mesh, angle range and vertical span. Toggle **Clips** to inspect the generated collision. Turn **Player Clip** back on in Hammer.

The optional **Request Open in Hammer after each rebuild** control sends a local `open_asset` request. It may switch tabs. Hammer can retain an older prefab in memory even after a successful request. **Save all pending edits** before using File Reload (default on the tested installation, Ctrl+Shift+F12) or reopening the map. Check collision before compiling.

## Use your own ramp

- Back up your map. Select one connected ramp’s visible world meshes in Hammer. Optionally create an object selection set named `SurfStudio` (Ctrl+R on the tested installation). Save.
- Choose **Edit / clip existing**. Confirm the file and highlighted mesh IDs. Ctrl-click to select multiple pieces. Double-click a prefab reference to inspect its source. **Latest saved VMAP** uses modification time and may pick a different file from the active tab.
- Review the slope, warp and seam warnings. Pick an output below. Check overlapping old clips before retiring any. The bounds check only finds top-level world clips. It can include unrelated objects and miss clips inside models, groups or prefabs.
- Edit only the visible mesh in the linked copy. Keep the generated prefab at world origin with zero rotation and unit scale. Save to rebuild. After closing SurfStudio, choose **Resume link** on the linked visual VMAP to rebuild and continue.

| Action | Result |
| --- | --- |
| Link map copy | Separate map containing the rest of the level, tracked meshes with physics disabled, a tracking JSON file and a clip prefab |
| Link ramp | Only the chosen meshes and their linked clip prefab |
| Save clipped copy | Standalone prefab with the selected visual meshes, UVs and clips |
| Clips only | Collision at the source coordinates. Disable original visual collision and remove duplicates yourself |
| Reshape in editor | Fits supported straight or circular paths to a new shell. Review orientation, first material and new UVs before exporting |

**Show generator** keeps recipe edits separate from the linked save. Create straight, curved or spiral banks and export a new prefab under `maps/prefabs/hammer_banks`. Recipes go in `recipes` beside the executable. Use unit prefab scale. The generator’s bank angle is the transverse slope. The linked view reports total face inclination, including downhill grade.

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
