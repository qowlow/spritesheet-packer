# spritesheet-packer

[![CI](https://github.com/qowlow/spritesheet-packer/actions/workflows/ci.yml/badge.svg)](https://github.com/qowlow/spritesheet-packer/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/)

A command-line sprite sheet packer and unpacker for game developers. Pack folders of PNG/WEBP frames—or convert animated GIFs directly—into optimized sprite sheets with frame deduplication, alpha trimming, and ready-to-use exports for **Roblox (Luau)**, **Godot 4**, **CSS**, and **JSON**.

## Features

- **GIF & Animated WebP Input:** Pass a `.gif` or animated `.webp` directly to extract frames, preserve per-frame timing, and pack them automatically.
- **Roblox Mode (`--roblox`):** Enforces Roblox's `1024x1024` max texture size, auto-splits large animations across multiple sheets, and generates a strict-typed `SpriteAnimator.luau` ModuleScript with native frame timing.
- **Frame Deduplication (`--dedupe` / `-d`):** Hashes each frame so identical frames are drawn only once on the texture while keeping the full playback sequence intact.
- **Shelf Bin-Packing & Grid Mode:** Packs differently sized frames tightly using a height-descending shelf algorithm, or falls back to uniform grids (`--grid` / `--columns`).
- **Alpha Trim (`--trim` / `-t`):** Strips empty transparent margins while preserving original frame sizes and offsets.
- **Edge Extrusion (`--extrude` / `-e`):** Clones border pixels outward to prevent bilinear filtering seams in 3D and Roblox engines.
- **Multi-Engine Exports (`--format`):** Export metadata for `json`, `roblox` (`.luau`), `godot` (`.tres` `SpriteFrames`), `css` (`.css`), or `all`.
- **Sheet Unpacker (`--unpack`):** Slice an existing uniform sprite sheet back into individual PNG files.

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

**Convert an animated GIF into a Roblox 1024x1024 sprite sheet + Luau animator:**
```bash
spritesheet-packer animation.gif -o sheet.png -m sheet.json --roblox --trim --dedupe
```

**Pack a folder of UI icons with shelf packing, resizing, and anti-bleed extrusion:**
```bash
spritesheet-packer ./frames -o icons.png -m icons.json --trim --resize 256x256 --extrude 1
```

**Export for all supported engines (JSON, Roblox Luau, Godot 4 `.tres`, and CSS):**
```bash
spritesheet-packer ./frames -o atlas.png -m atlas.json --trim --dedupe --format all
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
| `-o`, `--output` | `spritesheet.png` | Output image path (or output folder when using `--unpack`). |
| `-m`, `--metadata` | `spritesheet.json` | Output JSON path (also sets base filename for `.luau`/`.tres`/`.css`). |
| `-t`, `--trim` | `False` | Trim transparent margins while preserving original dimensions and offsets. |
| `-d`, `--dedupe` | `False` | Deduplicate identical frames on the packed texture. |
| `-p`, `--padding` | `2` | Pixels of padding between packed frames. |
| `-e`, `--extrude` | `0` | Duplicate border pixels by N px to prevent texture seams. |
| `-c`, `--columns` | `0` | Fixed grid column count (or columns when using `--unpack`). |
| `--rows` | `0` | Row count when using `--unpack`. |
| `--grid` | `False` | Force uniform grid packing instead of shelf bin-packing. |
| `--resize` | `None` | Resize frames to `WxH` (e.g. `256x256`) before packing. |
| `--max-size` | `2048` | Max canvas width/height (forced to `1024` with `--roblox`). |
| `--roblox` | `False` | Enforce `1024x1024` cap, multi-sheet split, and export `.luau`. |
| `--format` | `json` | Metadata export format(s): `json`, `roblox`, `godot`, `css`, or `all`. |
| `--unpack` | `False` | Slice a uniform grid sprite sheet back into individual PNG files. |
| `--cell-size` | `None` | Cell dimensions `WxH` for `--unpack`. |
| `--skip-empty` | `False` | Skip fully transparent cells when using `--unpack`. |

## Using the Generated Roblox Luau Module

Upload the generated PNG sheet(s) to Roblox, paste the `rbxassetid://...` IDs into `SpriteAnimator.Sheets`, and run:

```luau
local SpriteAnimator = require(path.to.SpriteAnimator)

-- Plays all frames in order using native GIF timing (or pass FPS = 24 to override)
local animator = SpriteAnimator.new(script.Parent.ImageLabel, nil, {
    Loop = true,
})

animator:Play()
```

## Running Tests

```bash
pip install -e ".[dev]"
pytest -v
```

## License

MIT License — see [LICENSE](LICENSE) for details.
