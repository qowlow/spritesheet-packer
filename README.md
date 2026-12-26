# spritesheet-packer 📦

A high-performance command-line utility for game developers to pack folders of individual PNG/WEBP animation frames into optimized grid or shelf-packed sprite sheets with detailed JSON manifests and ready-to-use Roblox Luau modules.

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/)

---

## Features

- **🚀 Intelligent Shelf Bin-Packing:** Height-Descending shelf algorithm dynamically packs frames of differing sizes into the tightest possible bounding area, saving up to 50% extra canvas space compared to naive uniform grid packing.
- **✂️ Alpha Trim (`--trim` / `-t`):** Automatically crops transparent margins while recording original offsets, frame dimensions, and pivot points so animations play seamlessly without jitter.
- **🧱 Roblox Developer Suite (`--roblox`):** Hard-caps texture dimensions to Roblox's maximum $1024 \times 1024$ pixels, auto-splits frames across multiple sheets if needed, and automatically exports a plug-and-play `SpriteAnimator.luau` ModuleScript.
- **🔤 Natural Alphanumeric Sorting:** Intelligently orders files by numeric values (`frame2.png` -> `frame10.png`), avoiding sorting traps caused by unpadded numbers.
- **🛡️ Edge Extrusion (`--extrude` / `-e`):** Clones border pixels outward to prevent sub-pixel texture bleeding and seam lines during bilinear scaling/interpolation in 3D and Roblox engines.
- **📐 Resize & Padding Controls:** Quick on-the-fly rescaling (`--resize WxH`) and custom inter-sprite padding to eliminate artifacting.

---

## Installation

Ensure you have Python 3.8+ installed, then install dependencies:

```bash
pip install -r requirements.txt
