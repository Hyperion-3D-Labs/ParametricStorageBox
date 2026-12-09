# Parametric Storage Box — Toolbox Designer for Fusion 360

A Fusion 360 add-in that generates a printable hinged, latched storage box: base and lid, bolt-through hinges and snap latches, compartments built into the base, one lift-out tray, label tabs and a lid label. Everything is driven from one dialog. The compartment ideas (pockets, label tabs, scoops) come from Gridfinity, but every size is free, in mm.

![Box, top view](ToolboxDesigner/wiki/figures/box.svg)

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

![Hinge](ToolboxDesigner/wiki/figures/hinge.svg)

## Install

1. Download or clone this repo.
2. In Fusion: **Utilities › Add-Ins** (Shift+S) › **Add-Ins** tab › green **+** › select the **`ToolboxDesigner`** folder inside the repo (not the repo root, because Fusion needs the folder name to match the add-in) › **Run**.
3. Open it from **Solid › Create › Toolbox Designer**.

After pulling an update: Shift+S › ToolboxDesigner › **Stop**, then **Run**. The version is shown in the add-in list and in the dialog's Fit box.

## Documentation

Open [`ToolboxDesigner/wiki/index.html`](ToolboxDesigner/wiki/index.html) in a browser, or use the **Help (wiki)** button on any tab of the dialog. Its geometry figures are true scale. They are generated from the add-in's own code by [`tools/make_figures.py`](ToolboxDesigner/tools/make_figures.py):

```
pip install shapely
python ToolboxDesigner/tools/make_figures.py
```

| | |
|---|---|
| ![Height](ToolboxDesigner/wiki/figures/height.svg) | ![Latch](ToolboxDesigner/wiki/figures/latch.svg) |
| ![Rim, tongue & groove](ToolboxDesigner/wiki/figures/rim_tongue.svg) | ![Rim, TPU gasket](ToolboxDesigner/wiki/figures/rim_gasket.svg) |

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
- The hinge, latch and rim layout follows the *X1/P1 Toolbox* model on MakerWorld (M3 × 30 hardware). Check that model's licence before redistributing anything derived from it.

## License

[CC BY-NC-SA 4.0](LICENSE): free to use, share and adapt with credit, for non-commercial purposes; adaptations must use the same licence.
