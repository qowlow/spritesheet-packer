# spritesheet-packer

A command-line utility for game developers to pack folders of PNG/WEBP animation frames into optimized grid or shelf-packed sprite sheets with JSON manifests and ready-to-use Roblox Luau modules.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

## Features

- **Intelligent Shelf Bin-Packing:** Height-Descending shelf packing dynamically fits frames of differing sizes into the tightest possible space.
- **Alpha Trim (`--trim` / `-t`):** Strips empty transparent margins while preserving original frame dimensions and offsets.
- **Roblox Mode (`--roblox`):** Enforces Roblox's 1024x1024 max texture size, auto-splits animations across multiple sheets if needed, and generates a plug-and-play `SpriteAnimator.luau` ModuleScript.
- **Natural Alphanumeric Sorting:** Sorts `frame2.png` before `frame10.png` without requiring zero-padded filenames.
- **Edge Extrusion (`--extrude` / `-e`):** Clones border pixels outward to prevent texture bleeding and seam lines in 3D/Roblox engines.
- **Resize & Padding Controls:** Supports on-the-fly rescaling (`--resize WxH`) and custom inter-sprite padding.

## Installation

Make sure Python 3.8+ is installed, then install the dependency:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python spritesheet_packer.py <input_folder> -o sheet.png -m sheet.json [options]
```

### Examples

**Standard shelf packing with alpha trim and padding:**
```bash
python spritesheet_packer.py ./frames -o spritesheet.png -m spritesheet.json --trim --padding 4
```

**Roblox mode (1024x1024 cap, multi-sheet split, generates `SpriteAnimator.luau`):**
```bash
python spritesheet_packer.py ./frames -o spritesheet.png -m spritesheet.json --roblox --trim
```

**Uniform grid mode:**
```bash
python spritesheet_packer.py ./frames -o spritesheet.png -m spritesheet.json --grid --columns 8
```

**Resizing and edge extrusion:**
```bash
python spritesheet_packer.py ./frames -o spritesheet.png -m spritesheet.json --resize 128x128 --extrude 1
```

## CLI Options

| Argument | Default | Description |
| :--- | :--- | :--- |
| `input_dir` | *Required* | Folder containing source image files. |
| `-o`, `--output` | `spritesheet.png` | Output path for the packed image. |
| `-m`, `--metadata` | `spritesheet.json` | Output path for the JSON frame manifest. |
| `-t`, `--trim` | `False` | Strip transparent margins while preserving pivot offsets. |
| `-p`, `--padding` | `2` | Pixels of padding between sprites. |
| `-e`, `--extrude` | `0` | Duplicate border pixels by N px to eliminate 3D seams. |
| `-c`, `--columns` | `0` | Force a uniform grid with N columns. |
| `--grid` | `False` | Force uniform grid layout instead of shelf packing. |
| `--resize` | `None` | Pre-resize images to `WxH` (e.g., `128x128`). |
| `--roblox` | `False` | Enforce 1024px limit, auto-split sheets, and export `.luau`. |
| `--max-size` | `2048` | Maximum canvas width/height. |

## Generated Outputs

### JSON Manifest (`spritesheet.json`)
```json
{
  "meta": {
    "app": "spritesheet-packer",
    "version": "1.1.0",
    "sheets": ["spritesheet.png"],
    "trim_enabled": true,
    "extrude_padding": 0,
    "padding": 2
  },
  "frames": {
    "walk_01": {
      "sheet": 0,
      "frame": {"x": 2, "y": 2, "w": 48, "h": 62},
      "spriteSourceSize": {"x": 8, "y": 2, "w": 48, "h": 62},
      "sourceSize": {"w": 64, "h": 64}
    }
  }
}
```

### Roblox Luau Module (`SpriteAnimator.luau`)
```luau
local SpriteAnimator = require(path.to.SpriteAnimator)

local animator = SpriteAnimator.new(script.Parent.ImageLabel, {"walk_01", "walk_02", "walk_03"}, {
    FPS = 12,
    Loop = true
})

animator:Play()
```

## License

MIT License - see [LICENSE](LICENSE) for details.
