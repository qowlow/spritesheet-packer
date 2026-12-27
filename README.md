# spritesheet-packer

[![CI](https://github.com/qowlow/spritesheet-packer/actions/workflows/ci.yml/badge.svg)](https://github.com/qowlow/spritesheet-packer/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

A fast, zero-bloat command-line sprite sheet packer and unpacker for game developers. Pack folders of PNG/WEBP frames—or convert animated GIFs directly—into optimized sprite sheets with frame deduplication, alpha trimming, proportional auto-fit scaling, an interactive HTML5 preview player, and ready-to-use exports for **Roblox (Luau)**, **Godot 4**, **CSS**, and **JSON**.

## Features

- **GIF & Animated WebP Input:** Pass a `.gif` or animated `.webp` directly to extract frames, keep per-frame timing, and pack them automatically.
- **Roblox Mode (`--roblox`):** Enforces Roblox's `1024x1024` max texture size, auto-splits large animations across multiple sheets, and generates a strict-typed `SpriteAnimator.luau` ModuleScript.
- **Interactive HTML5 Preview (`--preview`):** Generates a standalone browser preview player with Play/Pause, FPS slider, zoom, frame scrubber, and checkerboard background toggle.
- **Proportional Downscaling (`--max-frame WxH`):** Shrinks oversized icons or wide logos to fit within a box without stretching their aspect ratio.
- **Power-of-Two Sizing (`--pot`):** Pads output sheets to GPU-friendly power-of-two dimensions (`512`, `1024`, `2048`).
- **Frame Deduplication (`--dedupe` / `-d`):** Hashes each frame so identical frames are drawn only once on the texture while preserving the full playback sequence.
- **Alpha Trim (`--trim`) & Edge Extrusion (`--extrude`):** Strips empty transparent margins while preserving offsets, and clones border pixels to stop bilinear seam bleeding.
- **Debug Atlas Overlay (`--debug-boxes`):** Generates an annotated `_debug.png` showing packed bounding boxes and frame labels.
- **Project Config Files (`--config`):** Store reusable build presets in `.json` (or `.toml` on Python 3.11+).
- **Multi-Engine Exports (`--format`) & Unpacker (`--unpack`):** Export `json`, `roblox` (`.luau`), `godot` (`.tres`), `css`, or `all`—or slice existing grid sheets back into PNGs.

## Installation

Install directly as a CLI tool (requires Python 3.9+):

```bash
git clone [https://github.com/qowlow/spritesheet-packer.git](https://github.com/qowlow/spritesheet-packer.git)
cd spritesheet-packer
pip install .
```

Or run the script directly after installing Pillow:

```bash
pip install -r requirements.txt
```

## Usage Examples

**Convert an animated GIF into a Roblox 1024x1024 sprite sheet + Luau module + HTML5 preview:**
```bash
spritesheet-packer animation.gif -o sheet.png -m sheet.json --roblox --trim --dedupe --preview
```

**Pack high-res UI icons without stretching aspect ratio, padded to power-of-two with debug boxes:**
```bash
spritesheet-packer ./frames -o icons.png -m icons.json --trim --max-frame 256x256 --pot --extrude 1 --debug-boxes
```

**Run from a reusable project config file (`packer.json`):**
```bash
spritesheet-packer --config packer.json
```

Example `packer.json`:
```json
{
  "input-path": "./frames",
  "output": "dist/icons.png",
  "metadata": "dist/icons.json",
  "max-frame": "256x256",
  "trim": true,
  "dedupe": true,
  "pot": true,
  "roblox": true,
  "preview": true
}
```

**Unpack an existing grid sprite sheet into trimmed PNG frames:**
```bash
spritesheet-packer sheet.png --unpack --cell-size 128x128 --trim --skip-empty -o ./sliced
```

*(If running without `pip install .`, replace `spritesheet-packer` with `python spritesheet_packer.py`.)*

## CLI Options

| Option | Default | Description |
| :--- | :--- | :--- |
| `input_path` | *Required* | Folder of images, animated `.gif`/`.webp`, or sprite sheet (with `--unpack`). |
| `--config` | `None` | Path to a `.json` or `.toml` config file with default CLI options. |
| `-o`, `--output` | `spritesheet.png` | Output image path (or output folder when using `--unpack`). |
| `-m`, `--metadata` | `spritesheet.json` | Output JSON path (also sets stem for `.luau`/`.tres`/`.css`). |
| `-t`, `--trim` | `False` | Trim transparent margins while preserving original dimensions and offsets. |
| `-d`, `--dedupe` | `False` | Deduplicate identical frames on the packed texture. |
| `-p`, `--padding` | `2` | Pixels of padding between packed frames. |
| `-e`, `--extrude` | `0` | Duplicate border pixels by N px to prevent texture seams. |
| `-c`, `--columns` | `0` | Fixed grid column count (or columns when using `--unpack`). |
| `--rows` | `0` | Row count when using `--unpack`. |
| `--grid` | `False` | Force uniform grid packing instead of shelf bin-packing. |
| `--resize` | `None` | Stretch/resize every frame to exact `WxH` (e.g. `128x128`). |
| `--max-frame` | `None` | Proportionally downscale frames exceeding `WxH` while keeping aspect ratio. |
| `--max-size` | `2048` | Max canvas width/height (forced to `1024` with `--roblox`). |
| `--pot`, `--power-of-two` | `False` | Pad sheet dimensions up to power-of-two sizes (`512`, `1024`, `2048`). |
| `--roblox` | `False` | Enforce `1024x1024` cap, multi-sheet split, and export `.luau`. |
| `--format` | `json` | Metadata export format(s): `json`, `roblox`, `godot`, `css`, or `all`. |
| `--preview` | `False` | Generate an interactive HTML5 canvas preview player (`*_preview.html`). |
| `--debug-boxes` | `False` | Export an extra `*_debug.png` with bounding boxes and frame labels. |
| `--unpack` | `False` | Slice a uniform grid sprite sheet back into individual PNG files. |
| `--cell-size` | `None` | Cell dimensions `WxH` for `--unpack`. |
| `--skip-empty` | `False` | Skip fully transparent cells when using `--unpack`. |

## Running Tests

```bash
pip install -e ".[dev]"
pytest -v
```

## Contributing & License

See [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines. Licensed under the [MIT License](LICENSE).
