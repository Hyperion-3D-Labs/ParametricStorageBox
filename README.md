# Parametric Storage Box for Fusion 360

A Fusion 360 add-in that generates a printable hinged, latched storage box: base and lid, bolt-through hinges and snap latches, compartments built into the base, one lift-out tray, label tabs and a lid label. Everything is driven from one dialog. The compartment ideas (pockets, label tabs, scoops) come from Gridfinity, but every size is free, in mm.

![Box, top view](ParametricStorageBox/wiki/figures/box.svg)

## Features

- **Size:** Width (along the hinges), Depth (hinge → latch) and Height. Height can be generated automatically from the contents.
- **Hinges and latches:** pick the bolt (M2.5–M5) and its length, and everything scales from that. Holes are thread-forming, with a 45° teardrop top so they print round.
- **Seal:** tongue & groove, a TPU gasket (channel plus a separate printable ring), or none.
- **Compartments:**
  - Built into the base, plus one removable tray.
  - The layout editor starts with one compartment: split it vertically or horizontally, drag across compartments to merge, and set a per-pocket depth.
- **Labels:**
  - Offset tabs whose letters are a separate body, so they can be printed in a second (AMS) colour.
  - Floor labels.
  - A lid label with font, bold and underline options, drag-to-place preview, and engrave or 2-colour inlay styles.
- **Handle:** the tray handle always sits inside a divider wall, as close to the centre as possible.
- **Joints:** revolute joints for the lid and latches (0–180°), and a tray slide joint. The base is grounded.
- **Timeline:** no construction planes or lofts. Shared profiles use offset extrudes, so the timeline stays readable.
- **Build preview once:** edit freely, then preview on demand.

![Hinge](ParametricStorageBox/wiki/figures/hinge.svg)

## Install

1. Get the files, either way:
   - **ZIP:** on this page, **Code › Download ZIP**, then unzip it somewhere permanent (Fusion loads the add-in from that folder every time).
   - **Git:** `git clone https://github.com/Hyperion-3D-Labs/ParametricStorageBox.git`
2. In Fusion: **Utilities › Add-Ins** (Shift+S) › **Add-Ins** tab › green **+** › select the **`ParametricStorageBox`** folder *inside* the download (not the outer `ParametricStorageBox-main` folder from the ZIP, or the repo root, because Fusion needs the folder name to match the add-in) › **Run**.
3. Open it from **Solid › Create › Parametric Storage Box**.

**Updating:** download the ZIP again and replace the old files (or `git pull`), then Shift+S › ParametricStorageBox › **Stop**, then **Run**. The version is shown in the add-in list and in the dialog's Fit box.

**Upgrading from Toolbox Designer (before 1.11.0):** Shift+S › ToolboxDesigner › **Stop**, select it and remove it with the **−** button, then add the new `ParametricStorageBox` folder as in step 2. Boxes built with the old version can still be edited, and saved projects carry over.

## Documentation

Full documentation is on the **[Wiki](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki)**:

- [Installation](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Installation)
- [Box size](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Box-size) · [Height](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Height) · [Rim and seal](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Rim-and-seal) · [TPU gasket](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/TPU-gasket)
- [Hinge and latch](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Hinge-and-latch) · [Compartments](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Compartments) · [Layout editor](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Layout-editor)
- [Labels](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Labels) · [Lid label](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Lid-label) · [Walls and fillets](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Walls-and-fillets)
- [Printing and assembly](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Printing-and-assembly) · [Saved projects](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Saved-projects) · [Parameters](https://github.com/Hyperion-3D-Labs/ParametricStorageBox/wiki/Parameters)

The same content ships with the add-in as [`ParametricStorageBox/wiki/index.html`](ParametricStorageBox/wiki/index.html), opened by the **Help (wiki)** button on any tab of the dialog. Its geometry figures are true scale. They are generated from the add-in's own code by [`tools/make_figures.py`](ParametricStorageBox/tools/make_figures.py):

```
pip install shapely
python ParametricStorageBox/tools/make_figures.py
```

| | |
|---|---|
| ![Height](ParametricStorageBox/wiki/figures/height.svg) | ![Latch](ParametricStorageBox/wiki/figures/latch.svg) |
| ![Rim, tongue & groove](ParametricStorageBox/wiki/figures/rim_tongue.svg) | ![Rim, TPU gasket](ParametricStorageBox/wiki/figures/rim_gasket.svg) |

## Printing

| Part | Notes |
|---|---|
| Base | Print floor-down. The knuckle supports are 45°, so no supports are needed. |
| Lid | Print it flipped, with the top on the bed. |
| Tray | Print floor-down. |
| Latch | Print lying on its side, one per latch. |
| Gasket | Print in TPU (95A). |

Use 3 bolts per hinge/latch pair, of the size and length set in the dialog.

## Credits

- **Gridfinity** by Zack Freedman (MIT): the inspiration for the compartment, label-tab and scoop ideas. No Gridfinity geometry or dimensions are used.
- **FusionGridfinityGenerator** by Le0Michine (CC BY-NC-SA 4.0): the inspiration for merging compartments in a layout editor. No code or models were copied; this add-in is written from scratch.
- The hinge, latch and rim arrangement is a common printed-toolbox style, as used in the *X1/P1 Toolbox* on MakerWorld. No files or meshes from that model are included.

## License

[CC BY-NC-SA 4.0](LICENSE): free to use, share and adapt with credit, for non-commercial purposes; adaptations must use the same licence.
