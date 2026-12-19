# SurfStudio-HammerMod 2.1.0-beta.1

**Windows x64 public beta candidate for stock CS2 Hammer**

Download the Windows x64 ZIP, extract it and run SurfStudio-HammerMod.exe. Select your Workshop Tools addon and choose **Create example** for a first run. The matching Source ZIP includes the build scripts. Compare downloads with SHA256SUMS.txt.

## Changes

- Steam library discovery, remembered addon selection and a first-run setup window
- A linked view built from the saved geometry and serialized collision, separate from the recipe generator
- Faster save polling, external clip change detection and optional local Open in Hammer requests after rebuilding
- Support for uneven coplanar splits and diagnostics for sharp panel turns
- Mirrored outside turns now keep the longer exit extension on the low side. Very short outside edges are rejected.
- A locally generated example, GPLv3 source, dependency notices and portable tests

## What has been checked

19 automated tests passed on the development machine. The packaged app ran with an isolated settings directory, a separate addon tree and no Python on PATH. It exercised all six profiles plus a saved wedge edit. Its preview changed from 53.130° to 55.713° after the rebuild.

The earlier build was demonstrated with stock Hammer. This beta has not been tested on another physical PC. Automatic viewport refresh depends on Hammer’s cache. The new outside-turn adjustments have geometry tests only. Earlier in-game tests found speed loss on an outside joint. Keep outside turns experimental and test your own maps before publishing.

## Reporting problems

Include the beta version, Windows version, CS2 build, operation, exact warning, and whether a manual reload changed the result. For a collision issue include direction, speed and line. Attach a minimal example you can share and remove personal paths or private map content.
