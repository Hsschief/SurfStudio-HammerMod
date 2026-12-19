# SurfStudio-HammerMod 2.1.0-beta.2

**Link multiple ramps in your current Hammer map.** Beta 2 reads named object selection sets and rebuilds one shared collision prefab when you save. Hammer retains control of the level file.

Download the **Windows-x64.zip**, extract it to a writable folder and run SurfStudio-HammerMod.exe. [Read the illustrated walkthrough](https://github.com/Hsschief/SurfStudio-HammerMod/tree/v2.1.0-beta.2#link-current-map).

## First use

1. Back up the level. In Hammer create one object set per bank with Ctrl+R, named `SurfStudio 1`, `SurfStudio 2` and so on. Set the visible meshes’ physics to None and save.
2. Choose **Edit / clip existing… → Link current map** on the saved VMAP.
3. Place the generated prefab once at world origin with no rotation and unit scale. Save, wait for **Updated** and check the bank count. Restore visual physics if you cancel setup.
4. Add more numbered sets or edit the ramps and save. Choose **Resume link…** on the same map after restarting. Existing Beta 1 linked copies still use their tracking JSON.

## Verification and limits

The Windows build passed 21 tests and a packaged self-test. In a two-wedge stock Hammer fixture with the prefab placed programmatically, we added the second set in Hammer, raised one ridge and lowered the other in separate saves. Both riding clips matched the saved corners within 0.001 HU. Hammer displayed four player clips and one prefab after reloading.

Save all edits before using Ctrl+Shift+F12 if Hammer shows old collision. Check for duplicate clips manually. Only saved world meshes are supported. This was an editor test. In-game movement on this fixture was not tested. Outside turns remain experimental. The Windows build is unsigned.

The matching source ZIP, GPLv3 license, dependency notices and SHA256SUMS.txt accompany the release.
