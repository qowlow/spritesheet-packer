#!/usr/bin/env python3
"""
spritesheet_packer.py - Production-grade sprite sheet packer and unpacker with
animated GIF/WebP support, frame deduplication, alpha trimming, proportional
auto-fit scaling, power-of-two sizing, interactive HTML5 preview, debug overlays,
config files, and multi-engine exports (Roblox Luau, Godot 4, CSS, JSON).
"""

import argparse
import hashlib
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple
from PIL import Image, ImageDraw

try:
    import tomllib  # Python 3.11+
except ImportError:
    tomllib = None

VERSION = "1.3.0"
IMAGE_EXTENSIONS = {".png", ".webp", ".jpg", ".jpeg"}
ANIMATED_EXTENSIONS = {".gif", ".webp"}


def natural_sort_key(text: str):
    """Sort strings containing numbers naturally (e.g. frame2 before frame10)."""
    return [int(part) if part.isdigit() else part.lower() for part in re.split(r"(\d+)", text)]


def sanitize_css_name(name: str, fallback: str) -> str:
    """Convert an arbitrary frame name into a safe CSS class suffix."""
    cleaned = re.sub(r"[^a-zA-Z0-9_-]+", "-", name).strip("-")
    if not cleaned or cleaned[0].isdigit():
        return f"{fallback}-{cleaned}" if cleaned else fallback
    return cleaned


def next_power_of_two(value: int) -> int:
    """Return the smallest power of two greater than or equal to value."""
    if value <= 1:
        return 1
    return 1 << (value - 1).bit_length()


def parse_dimensions(value: str, flag_name: str) -> Tuple[int, int]:
    """Parse a WxH string like '128x128' into a (width, height) tuple."""
    match = re.match(r"^(\d+)x(\d+)$", value.strip().lower())
    if not match:
        raise ValueError(f"{flag_name} must be in format WxH (e.g. 128x128), got '{value}'")
    width, height = int(match.group(1)), int(match.group(2))
    if width <= 0 or height <= 0:
        raise ValueError(f"{flag_name} dimensions must be positive integers.")
    return width, height


def load_config_file(config_path: Path) -> Dict[str, Any]:
    """Load CLI defaults from a .json or .toml config file."""
    if not config_path.is_file():
        raise FileNotFoundError(f"Config file '{config_path}' does not exist.")

    suffix = config_path.suffix.lower()
    raw_text = config_path.read_text(encoding="utf-8")

    if suffix == ".json":
        data = json.loads(raw_text)
    elif suffix == ".toml":
        if tomllib is None:
            raise RuntimeError(
                "TOML config files require Python 3.11+. Use a .json config file on Python 3.10."
            )
        data = tomllib.loads(raw_text)
    else:
        raise ValueError(f"Unsupported config format '{suffix}'. Use .json or .toml.")

    if not isinstance(data, dict):
        raise ValueError("Config file root must be a key-value object/table.")

    normalized: Dict[str, Any] = {}
    for key, val in data.items():
        norm_key = str(key).replace("-", "_")
        if norm_key == "format" and isinstance(val, str):
            val = [val]
        normalized[norm_key] = val
    return normalized


def trim_transparent_borders(img: Image.Image) -> Tuple[Image.Image, Tuple[int, int, int, int]]:
    """
    Trim fully transparent edges using the alpha channel.
    Returns: (trimmed_img, (offset_x, offset_y, orig_w, orig_h))
    """
    if img.mode != "RGBA":
        img = img.convert("RGBA")

    bbox = img.getchannel("A").getbbox()
    if not bbox:
        return img.crop((0, 0, 1, 1)), (0, 0, img.width, img.height)

    left, top, right, bottom = bbox
    trimmed = img.crop((left, top, right, bottom))
    return trimmed, (left, top, img.width, img.height)


def extrude_edges(img: Image.Image, amount: int) -> Image.Image:
    """Extrude boundary pixels outward by `amount` px to prevent bilinear bleeding seams."""
    if amount <= 0:
        return img

    w, h = img.size
    new_w, new_h = w + 2 * amount, h + 2 * amount
    ext_img = Image.new("RGBA", (new_w, new_h), (0, 0, 0, 0))
    ext_img.paste(img, (amount, amount))

    top_strip = ext_img.crop((amount, amount, amount + w, amount + 1))
    bot_strip = ext_img.crop((amount, amount + h - 1, amount + w, amount + h))
    left_strip = ext_img.crop((amount, amount, amount + 1, amount + h))
    right_strip = ext_img.crop((amount + w - 1, amount, amount + w, amount + h))

    for i in range(amount):
        ext_img.paste(top_strip, (amount, i))
        ext_img.paste(bot_strip, (amount, amount + h + i))
        ext_img.paste(left_strip, (i, amount))
        ext_img.paste(right_strip, (amount + w + i, amount))

    ext_img.paste(img.crop((0, 0, 1, 1)).resize((amount, amount)), (0, 0))
    ext_img.paste(img.crop((w - 1, 0, w, 1)).resize((amount, amount)), (amount + w, 0))
    ext_img.paste(img.crop((0, h - 1, 1, h)).resize((amount, amount)), (0, amount + h))
    ext_img.paste(img.crop((w - 1, h - 1, w, h)).resize((amount, amount)), (amount + w, amount + h))

    return ext_img


def load_frames_from_source(input_path: Path) -> List[Dict]:
    """
    Load RGBA frames either from a directory of images or an animated GIF/WebP file.
    Returns list of dicts: {'name': str, 'img': Image, 'duration_ms': Optional[int]}
    """
    loaded: List[Dict] = []

    if input_path.is_file():
        if input_path.suffix.lower() not in ANIMATED_EXTENSIONS:
            raise ValueError(
                f"Single-file packing supports animated GIF/WEBP files, got '{input_path.suffix}'."
            )
        with Image.open(input_path) as anim:
            n_frames = getattr(anim, "n_frames", 1)
            pad_width = max(2, len(str(n_frames)))
            for idx in range(n_frames):
                anim.seek(idx)
                frame_img = anim.convert("RGBA").copy()
                duration = anim.info.get("duration", 100)
                if not isinstance(duration, (int, float)) or duration <= 0:
                    duration = 100
                loaded.append({
                    "name": f"{input_path.stem}_{idx + 1:0{pad_width}d}",
                    "img": frame_img,
                    "duration_ms": int(duration),
                })
        return loaded

    if input_path.is_dir():
        image_files = [
            f for f in input_path.iterdir()
            if f.is_file() and f.suffix.lower() in IMAGE_EXTENSIONS
        ]
        image_files.sort(key=lambda f: natural_sort_key(f.name))
        for f_path in image_files:
            try:
                with Image.open(f_path) as img:
                    loaded.append({
                        "name": f_path.stem,
                        "img": img.convert("RGBA").copy(),
                        "duration_ms": None,
                    })
            except Exception as exc:
                print(f"Warning: Failed to load {f_path.name}: {exc}", file=sys.stderr)
        return loaded

    raise FileNotFoundError(f"Input path '{input_path}' does not exist.")


def unpack_sheet(
    sheet_path: Path,
    output_dir: Path,
    cols: int = 0,
    rows: int = 0,
    cell_size: Optional[Tuple[int, int]] = None,
    trim: bool = False,
    skip_empty: bool = False,
    prefix: str = "frame",
) -> List[Path]:
    """Slice a uniform grid sprite sheet back into individual PNG images."""
    if not sheet_path.is_file():
        raise FileNotFoundError(f"Sprite sheet '{sheet_path}' does not exist.")

    with Image.open(sheet_path) as src:
        img = src.convert("RGBA")

    if cell_size:
        cell_w, cell_h = cell_size
        cols = img.width // cell_w
        rows = img.height // cell_h
    elif cols > 0 and rows > 0:
        cell_w = img.width // cols
        cell_h = img.height // rows
    else:
        raise ValueError("Unpack mode requires either --cell-size WxH or both --columns and --rows.")

    if cols <= 0 or rows <= 0 or cell_w <= 0 or cell_h <= 0:
        raise ValueError("Invalid grid dimensions for the given sprite sheet size.")

    output_dir.mkdir(parents=True, exist_ok=True)
    saved_paths: List[Path] = []
    total_cells = cols * rows
    pad_width = max(2, len(str(total_cells)))

    idx = 0
    for r in range(rows):
        for c in range(cols):
            box = (c * cell_w, r * cell_h, (c + 1) * cell_w, (r + 1) * cell_h)
            cell = img.crop(box)
            if skip_empty and cell.getchannel("A").getbbox() is None:
                continue
            if trim:
                cell, _ = trim_transparent_borders(cell)
            idx += 1
            out_file = output_dir / f"{prefix}_{idx:0{pad_width}d}.png"
            cell.save(out_file)
            saved_paths.append(out_file)

    return saved_paths


def pack_shelf(
    sprites: List[Dict],
    max_width: int,
    max_height: int,
    padding: int,
    extrude: int,
) -> Tuple[List[Dict], List[Dict], int, int]:
    """
    Shelf bin-packing algorithm (Height-Descending).
    Returns: (placed_sprites, unplaced_sprites, sheet_w, sheet_h)
    """
    sprites_sorted = sorted(
        sprites,
        key=lambda s: (s["h"] + 2 * extrude, s["w"] + 2 * extrude),
        reverse=True,
    )

    placed: List[Dict] = []
    unplaced: List[Dict] = []

    current_x = padding
    current_y = padding
    shelf_height = 0
    sheet_w = 0
    sheet_h = 0

    for s in sprites_sorted:
        total_w = s["w"] + 2 * extrude
        total_h = s["h"] + 2 * extrude

        if total_w + 2 * padding > max_width or total_h + 2 * padding > max_height:
            unplaced.append(s)
            continue

        if current_x + total_w + padding > max_width:
            current_x = padding
            current_y += shelf_height + padding
            shelf_height = 0

        if current_y + total_h + padding > max_height:
            unplaced.append(s)
            continue

        s_placed = s.copy()
        s_placed["x"] = current_x + extrude
        s_placed["y"] = current_y + extrude
        placed.append(s_placed)

        current_x += total_w + padding
        shelf_height = max(shelf_height, total_h)
        sheet_w = max(sheet_w, current_x)
        sheet_h = max(sheet_h, current_y + shelf_height + padding)

    return placed, unplaced, max(sheet_w, padding * 2), max(sheet_h, padding * 2)


def pack_grid(
    sprites: List[Dict],
    columns: int,
    padding: int,
    extrude: int,
) -> Tuple[List[Dict], int, int]:
    """Pack sprites into a uniform grid layout."""
    if not sprites:
        return [], 0, 0

    max_w = max(s["w"] for s in sprites)
    max_h = max(s["h"] for s in sprites)
    cell_w = max_w + 2 * extrude
    cell_h = max_h + 2 * extrude

    num_sprites = len(sprites)
    cols = columns if columns > 0 else math.ceil(math.sqrt(num_sprites))
    rows = math.ceil(num_sprites / cols)

    sheet_w = padding + cols * (cell_w + padding)
    sheet_h = padding + rows * (cell_h + padding)

    placed: List[Dict] = []
    for idx, s in enumerate(sprites):
        c = idx % cols
        r = idx // cols
        s_placed = s.copy()
        s_placed["x"] = padding + c * (cell_w + padding) + extrude + (max_w - s["w"]) // 2
        s_placed["y"] = padding + r * (cell_h + padding) + extrude + (max_h - s["h"]) // 2
        placed.append(s_placed)

    return placed, sheet_w, sheet_h


def draw_debug_overlay(canvas: Image.Image, placed_sprites: List[Dict]) -> Image.Image:
    """Draw colored bounding boxes and frame labels onto a copy of a packed sheet."""
    debug_img = canvas.copy()
    draw = ImageDraw.Draw(debug_img)
    palette = [
        (0, 229, 255, 255),
        (255, 64, 129, 255),
        (118, 255, 3, 255),
        (255, 196, 0, 255),
    ]

    for idx, p in enumerate(placed_sprites):
        color = palette[idx % len(palette)]
        x0, y0 = p["x"], p["y"]
        x1, y1 = x0 + p["w"] - 1, y0 + p["h"] - 1
        draw.rectangle((x0, y0, x1, y1), outline=color, width=1)
        label = p["name"][:18]
        draw.rectangle((x0, y0, min(x1, x0 + len(label) * 6 + 4), min(y1, y0 + 12)), fill=(0, 0, 0, 180))
        draw.text((x0 + 2, y0 + 1), label, fill=color)

    return debug_img


def generate_luau_module(sheet_files: List[str], resolved_frames: List[Dict]) -> str:
    """Generate a strict-typed Roblox Luau SpriteAnimator ModuleScript."""
    lua_sheets = ",\n\t".join(
        [f'"rbxassetid://0" -- {name} (replace 0 with your uploaded Asset ID)' for name in sheet_files]
    )
    sequence_entries = ", ".join([f'"{f["name"]}"' for f in resolved_frames])

    frames_lua = []
    for f in resolved_frames:
        duration_line = (
            f"\t\tduration = {f['duration_ms'] / 1000:.4f},\n"
            if f.get("duration_ms") is not None
            else ""
        )
        frame_str = (
            f'\t["{f["name"]}"] = {{\n'
            f'\t\tsheet = {f["sheet_idx"] + 1},\n'
            f'\t\tx = {f["x"]}, y = {f["y"]}, w = {f["w"]}, h = {f["h"]},\n'
            f'\t\torig_w = {f["orig_w"]}, orig_h = {f["orig_h"]},\n'
            f'\t\toff_x = {f["offset_x"]}, off_y = {f["offset_y"]},\n'
            f"{duration_line}"
            f"\t}}"
        )
        frames_lua.append(frame_str)

    frames_block = ",\n".join(frames_lua)

    return f"""--!strict
-- SpriteAnimator.luau generated by spritesheet-packer v{VERSION}
-- Attach to an ImageLabel or ImageButton to play sprite sheet animations.

local RunService = game:GetService("RunService")

export type FrameInfo = {{
\tsheet: number,
\tx: number,
\ty: number,
\tw: number,
\th: number,
\torig_w: number,
\torig_h: number,
\toff_x: number,
\toff_y: number,
\tduration: number?,
}}

export type AnimationConfig = {{
\tFPS: number?,
\tLoop: boolean?,
\tOnComplete: (() -> ())?,
}}

local SpriteAnimator = {{}}
SpriteAnimator.__index = SpriteAnimator

SpriteAnimator.Sheets = {{
\t{lua_sheets}
}}

SpriteAnimator.DefaultSequence = {{ {sequence_entries} }}

SpriteAnimator.Frames = {{
{frames_block}
}} :: {{ [string]: FrameInfo }}

function SpriteAnimator.new(imageLabel: ImageLabel, frameSequence: {{ string }}?, config: AnimationConfig?)
\tlocal self = setmetatable({{}}, SpriteAnimator)
\tself.ImageLabel = imageLabel
\tself.Sequence = frameSequence or SpriteAnimator.DefaultSequence
\tself.FPS = config and config.FPS or nil
\tself.Loop = if config and config.Loop ~= nil then config.Loop else true
\tself.OnComplete = config and config.OnComplete or nil
\tself.CurrentIndex = 1
\tself.Playing = false
\tself._elapsed = 0
\tself._connection = nil :: RBXScriptConnection?

\treturn self
end

function SpriteAnimator:SetFrame(frameName: string)
\tlocal info = SpriteAnimator.Frames[frameName]
\tif not info then
\t\treturn
\tend

\tself.ImageLabel.Image = SpriteAnimator.Sheets[info.sheet]
\tself.ImageLabel.ImageRectOffset = Vector2.new(info.x, info.y)
\tself.ImageLabel.ImageRectSize = Vector2.new(info.w, info.h)
end

function SpriteAnimator:_getFrameDuration(frameName: string): number
\tif self.FPS and self.FPS > 0 then
\t\treturn 1 / self.FPS
\tend
\tlocal info = SpriteAnimator.Frames[frameName]
\tif info and info.duration and info.duration > 0 then
\t\treturn info.duration
\tend
\treturn 1 / 15
end

function SpriteAnimator:Play()
\tif self.Playing or #self.Sequence == 0 then
\t\treturn
\tend
\tself.Playing = true
\tself._elapsed = 0
\tself:SetFrame(self.Sequence[self.CurrentIndex])

\tself._connection = RunService.Heartbeat:Connect(function(dt: number)
\t\tif not self.Playing then
\t\t\treturn
\t\tend
\t\tself._elapsed += dt
\t\tlocal frameDuration = self:_getFrameDuration(self.Sequence[self.CurrentIndex])

\t\tif self._elapsed >= frameDuration then
\t\t\tself._elapsed -= frameDuration
\t\t\tself.CurrentIndex += 1

\t\t\tif self.CurrentIndex > #self.Sequence then
\t\t\t\tif self.Loop then
\t\t\t\t\tself.CurrentIndex = 1
\t\t\t\telse
\t\t\t\t\tself:Stop()
\t\t\t\t\tif self.OnComplete then
\t\t\t\t\t\tself.OnComplete()
\t\t\t\t\tend
\t\t\t\t\treturn
\t\t\t\tend
\t\t\tend
\t\t\tself:SetFrame(self.Sequence[self.CurrentIndex])
\t\tend
\tend)
end

function SpriteAnimator:Pause()
\tself.Playing = false
\tif self._connection then
\t\tself._connection:Disconnect()
\t\tself._connection = nil
\tend
end

function SpriteAnimator:Resume()
\tself:Play()
end

function SpriteAnimator:Stop()
\tself:Pause()
\tself.CurrentIndex = 1
\tself._elapsed = 0
end

function SpriteAnimator:Destroy()
\tself:Stop()
end

return SpriteAnimator
"""


def generate_css(sheet_files: List[str], resolved_frames: List[Dict]) -> str:
    """Generate a CSS sprite stylesheet for web projects."""
    lines = [f"/* Generated by spritesheet-packer v{VERSION} */", ""]

    for idx, sheet_name in enumerate(sheet_files):
        lines.append(
            f".sprite-sheet-{idx + 1} {{\n"
            f"  background-image: url('{sheet_name}');\n"
            f"  background-repeat: no-repeat;\n"
            f"  display: inline-block;\n"
            f"}}\n"
        )

    for idx, f in enumerate(resolved_frames):
        cls = sanitize_css_name(f["name"], f"frame-{idx + 1}")
        lines.append(
            f".sprite-{cls} {{\n"
            f"  width: {f['w']}px;\n"
            f"  height: {f['h']}px;\n"
            f"  background-position: -{f['x']}px -{f['y']}px;\n"
            f"}}\n"
        )

    return "\n".join(lines)


def generate_godot_tres(sheet_files: List[str], resolved_frames: List[Dict]) -> str:
    """Generate a Godot 4 SpriteFrames (.tres) resource."""
    load_steps = len(sheet_files) + len(resolved_frames) + 1
    lines = [
        f'[gd_resource type="SpriteFrames" load_steps={load_steps} format=3]',
        "",
    ]

    for idx, sheet_name in enumerate(sheet_files):
        lines.append(
            f'[ext_resource type="Texture2D" path="res://{sheet_name}" id="{idx + 1}_sheet"]'
        )
    lines.append("")

    for idx, f in enumerate(resolved_frames):
        lines.append(f'[sub_resource type="AtlasTexture" id="AtlasTexture_{idx}"]')
        lines.append(f'atlas = ExtResource("{f["sheet_idx"] + 1}_sheet")')
        lines.append(f'region = Rect2({f["x"]}, {f["y"]}, {f["w"]}, {f["h"]})')
        lines.append("")

    durations = [f["duration_ms"] for f in resolved_frames if f.get("duration_ms")]
    avg_fps = round(1000.0 / (sum(durations) / len(durations)), 2) if durations else 12.0
    base_ms = 1000.0 / avg_fps if avg_fps > 0 else 100.0

    frame_entries = []
    for idx, f in enumerate(resolved_frames):
        rel_duration = round(f["duration_ms"] / base_ms, 3) if f.get("duration_ms") else 1.0
        frame_entries.append(
            "{\n"
            f'"duration": {rel_duration},\n'
            f'"texture": SubResource("AtlasTexture_{idx}")\n'
            "}"
        )

    frames_joined = ", ".join(frame_entries)
    lines.extend([
        "[resource]",
        "animations = [{",
        f'"frames": [{frames_joined}],',
        '"loop": true,',
        '"name": &"default",',
        f'"speed": {avg_fps}',
        "}]",
        "",
    ])
    return "\n".join(lines)


def generate_preview_html(sheet_files: List[str], resolved_frames: List[Dict], title: str) -> str:
    """Generate a self-contained HTML5 canvas preview player for the packed sprite sheet."""
    payload = {
        "sheets": sheet_files,
        "frames": [
            {
                "name": f["name"],
                "sheet": f["sheet_idx"],
                "x": f["x"],
                "y": f["y"],
                "w": f["w"],
                "h": f["h"],
                "orig_w": f["orig_w"],
                "orig_h": f["orig_h"],
                "off_x": f["offset_x"],
                "off_y": f["offset_y"],
                "duration_ms": f["duration_ms"],
            }
            for f in resolved_frames
        ],
    }
    safe_json = json.dumps(payload).replace("</", "<\\/")

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{title} - Sprite Sheet Preview</title>
<style>
  :root {{ color-scheme: dark; }}
  body {{ font-family: system-ui, sans-serif; margin: 0; padding: 24px; background: #111418; color: #e6edf3; display: flex; flex-direction: column; align-items: center; gap: 16px; }}
  h1 {{ margin: 0; font-size: 1.2rem; font-weight: 600; }}
  .stage {{ padding: 16px; border-radius: 10px; border: 1px solid #2d333b; display: flex; align-items: center; justify-content: center; min-width: 240px; min-height: 240px; }}
  .bg-checker {{ background-image: linear-gradient(45deg, #2b3036 25%, transparent 25%), linear-gradient(-45deg, #2b3036 25%, transparent 25%), linear-gradient(45deg, transparent 75%, #2b3036 75%), linear-gradient(-45deg, transparent 75%, #2b3036 75%); background-size: 20px 20px; background-position: 0 0, 0 10px, 10px -10px, -10px 0; background-color: #1c2128; }}
  .bg-dark {{ background: #0d1117; }}
  .bg-light {{ background: #f3f4f6; }}
  canvas {{ image-rendering: pixelated; max-width: 90vw; max-height: 60vh; }}
  .controls {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; justify-content: center; background: #161b22; padding: 12px 16px; border-radius: 8px; border: 1px solid #30363d; }}
  button, select {{ background: #21262d; color: #e6edf3; border: 1px solid #30363d; border-radius: 6px; padding: 6px 12px; cursor: pointer; }}
  button:hover {{ background: #30363d; }}
  label {{ font-size: 0.88rem; display: flex; align-items: center; gap: 6px; }}
  .info {{ font-family: ui-monospace, monospace; font-size: 0.85rem; color: #8b949e; }}
</style>
</head>
<body>
  <h1>{title} — Sprite Sheet Preview (v{VERSION})</h1>
  <div id="stage" class="stage bg-checker">
    <canvas id="canvas"></canvas>
  </div>
  <div class="controls">
    <button id="toggleBtn">Pause</button>
    <button id="prevBtn">Prev</button>
    <button id="nextBtn">Next</button>
    <label>Frame <input id="scrubber" type="range" min="0" value="0" /></label>
    <label>FPS <input id="fpsInput" type="range" min="1" max="60" value="12" /><span id="fpsVal">12</span></label>
    <label>Zoom <input id="zoomInput" type="range" min="1" max="6" value="1" /><span id="zoomVal">1x</span></label>
    <select id="bgSelect">
      <option value="bg-checker">Checkerboard</option>
      <option value="bg-dark">Dark</option>
      <option value="bg-light">Light</option>
    </select>
  </div>
  <div id="info" class="info">Loading sheets...</div>
<script>
  const DATA = {safe_json};
  const canvas = document.getElementById('canvas');
  const ctx = canvas.getContext('2d');
  const info = document.getElementById('info');
  const scrubber = document.getElementById('scrubber');
  const fpsInput = document.getElementById('fpsInput');
  const fpsVal = document.getElementById('fpsVal');
  const zoomInput = document.getElementById('zoomInput');
  const zoomVal = document.getElementById('zoomVal');
  const toggleBtn = document.getElementById('toggleBtn');
  const stage = document.getElementById('stage');

  const maxW = Math.max(...DATA.frames.map(f => f.orig_w), 1);
  const maxH = Math.max(...DATA.frames.map(f => f.orig_h), 1);
  let zoom = 1;
  let idx = 0;
  let playing = true;
  let lastTs = 0;
  let acc = 0;

  scrubber.max = Math.max(DATA.frames.length - 1, 0);

  function resizeCanvas() {{
    canvas.width = maxW * zoom;
    canvas.height = maxH * zoom;
    ctx.imageSmoothingEnabled = false;
  }}

  const images = DATA.sheets.map(src => {{
    const img = new Image();
    img.src = src;
    return img;
  }});

  function renderFrame() {{
    const f = DATA.frames[idx];
    const sheetImg = images[f.sheet];
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (sheetImg && sheetImg.complete && sheetImg.naturalWidth > 0) {{
      const dx = Math.floor((maxW - f.orig_w) / 2 + f.off_x) * zoom;
      const dy = Math.floor((maxH - f.orig_h) / 2 + f.off_y) * zoom;
      ctx.drawImage(sheetImg, f.x, f.y, f.w, f.h, dx, dy, f.w * zoom, f.h * zoom);
    }}
    scrubber.value = idx;
    info.textContent = `Frame ${{idx + 1}}/${{DATA.frames.length}} | ${{f.name}} | sheet ${{f.sheet + 1}} (${{f.x}}, ${{f.y}}, ${{f.w}}x${{f.h}}) | orig ${{f.orig_w}}x${{f.orig_h}}`;
  }}

  function loop(ts) {{
    if (!lastTs) lastTs = ts;
    const dt = ts - lastTs;
    lastTs = ts;
    if (playing && DATA.frames.length > 1) {{
      acc += dt;
      const f = DATA.frames[idx];
      const stepMs = 1000 / Number(fpsInput.value);
      if (acc >= stepMs) {{
        acc %= stepMs;
        idx = (idx + 1) % DATA.frames.length;
        renderFrame();
      }}
    }}
    requestAnimationFrame(loop);
  }}

  toggleBtn.onclick = () => {{ playing = !playing; toggleBtn.textContent = playing ? 'Pause' : 'Play'; }};
  document.getElementById('prevBtn').onclick = () => {{ idx = (idx - 1 + DATA.frames.length) % DATA.frames.length; renderFrame(); }};
  document.getElementById('nextBtn').onclick = () => {{ idx = (idx + 1) % DATA.frames.length; renderFrame(); }};
  scrubber.oninput = (e) => {{ idx = Number(e.target.value); renderFrame(); }};
  fpsInput.oninput = (e) => {{ fpsVal.textContent = e.target.value; }};
  zoomInput.oninput = (e) => {{ zoom = Number(e.target.value); zoomVal.textContent = zoom + 'x'; resizeCanvas(); renderFrame(); }};
  document.getElementById('bgSelect').onchange = (e) => {{ stage.className = 'stage ' + e.target.value; }};

  Promise.all(images.map(img => new Promise(res => {{ img.onload = res; img.onerror = res; }}))).then(() => {{
    resizeCanvas();
    renderFrame();
    requestAnimationFrame(loop);
  }});
</script>
</body>
</html>
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="spritesheet-packer",
        description=f"spritesheet-packer v{VERSION} - Sprite sheet packer & unpacker for game developers.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "input_path",
        nargs="?",
        default=None,
        type=str,
        help="Input folder of images, animated GIF/WEBP file, or sprite sheet (with --unpack).",
    )
    parser.add_argument(
        "--config",
        type=str,
        default=None,
        help="Path to a .json or .toml config file providing default CLI options.",
    )
    parser.add_argument(
        "-o", "--output",
        type=str,
        default="spritesheet.png",
        help="Output spritesheet image path (or output folder when using --unpack).",
    )
    parser.add_argument(
        "-m", "--metadata",
        type=str,
        default="spritesheet.json",
        help="Output JSON metadata path (also determines stem for .luau/.css/.tres exports).",
    )
    parser.add_argument("-p", "--padding", type=int, default=2, help="Padding between frames in pixels.")
    parser.add_argument("-e", "--extrude", type=int, default=0, help="Extrude border pixels by N px to prevent seams.")
    parser.add_argument("-t", "--trim", action="store_true", help="Trim transparent margins while preserving offsets.")
    parser.add_argument("-d", "--dedupe", action="store_true", help="Deduplicate identical frames on the packed texture.")
    parser.add_argument("-c", "--columns", type=int, default=0, help="Force fixed grid column count (or unpack columns).")
    parser.add_argument("--rows", type=int, default=0, help="Row count when using --unpack.")
    parser.add_argument("--grid", action="store_true", help="Force uniform grid packing instead of shelf bin-packing.")
    parser.add_argument("--resize", type=str, help="Stretch/resize every frame to exact WxH (e.g. 128x128).")
    parser.add_argument(
        "--max-frame",
        type=str,
        help="Proportionally downscale frames exceeding WxH (e.g. 256x256) without distorting aspect ratio.",
    )
    parser.add_argument("--max-size", type=int, default=2048, help="Max sheet width/height (1024 when --roblox is set).")
    parser.add_argument(
        "--pot",
        "--power-of-two",
        dest="pot",
        action="store_true",
        help="Pad output sheet width and height up to GPU-friendly power-of-two dimensions.",
    )
    parser.add_argument(
        "--roblox",
        action="store_true",
        help="Roblox target: enforces 1024x1024 max, multi-sheet split, and exports SpriteAnimator .luau.",
    )
    parser.add_argument(
        "--format",
        nargs="+",
        choices=["json", "roblox", "godot", "css", "all"],
        default=["json"],
        help="Metadata export format(s): json, roblox, godot, css, or all.",
    )
    parser.add_argument("--preview", action="store_true", help="Generate an interactive HTML5 animation preview page.")
    parser.add_argument("--debug-boxes", action="store_true", help="Save an extra debug PNG with bounding boxes and labels.")
    parser.add_argument("--unpack", action="store_true", help="Slice an existing grid sprite sheet into individual PNGs.")
    parser.add_argument("--cell-size", type=str, help="Cell size WxH (e.g. 128x128) for --unpack.")
    parser.add_argument("--skip-empty", action="store_true", help="Skip completely transparent cells during --unpack.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {VERSION}")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    pre_args, _ = parser.parse_known_args(argv)

    if pre_args.config:
        try:
            config_defaults = load_config_file(Path(pre_args.config))
            valid_dests = {action.dest for action in parser._actions}
            unknown = sorted(set(config_defaults.keys()) - valid_dests)
            if unknown:
                raise ValueError(f"Unknown option(s) in config file: {', '.join(unknown)}")
            parser.set_defaults(**config_defaults)
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    args = parser.parse_args(argv)

    if not args.input_path:
        print("Error: input_path is required (pass it on the command line or via --config).", file=sys.stderr)
        return 1

    input_path = Path(args.input_path)

    # Unpack mode
    if args.unpack:
        try:
            cell_size = parse_dimensions(args.cell_size, "--cell-size") if args.cell_size else None
            out_dir = Path(args.output if args.output != "spritesheet.png" else "unpacked_frames")
            saved = unpack_sheet(
                sheet_path=input_path,
                output_dir=out_dir,
                cols=args.columns,
                rows=args.rows,
                cell_size=cell_size,
                trim=args.trim,
                skip_empty=args.skip_empty,
                prefix=input_path.stem,
            )
            print(f"Unpacked {len(saved)} frame(s) into '{out_dir}'.")
            return 0
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1

    # Export formats
    formats = set(args.format)
    if "all" in formats:
        formats = {"json", "roblox", "godot", "css"}
    if args.roblox:
        formats.add("roblox")

    target_max_size = 1024 if args.roblox else args.max_size

    target_size = None
    max_frame_size = None
    try:
        if args.resize:
            target_size = parse_dimensions(args.resize, "--resize")
        if args.max_frame:
            max_frame_size = parse_dimensions(args.max_frame, "--max-frame")
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    try:
        raw_frames = load_frames_from_source(input_path)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    if not raw_frames:
        print(f"Error: No valid images found in '{args.input_path}'.", file=sys.stderr)
        return 1

    print(f"Processing {len(raw_frames)} frame(s) from '{args.input_path}'...")

    frame_records: List[Dict] = []
    unique_sprites: Dict[str, Dict] = {}
    total_raw_area = 0
    total_trimmed_area = 0

    for idx, item in enumerate(raw_frames):
        img = item["img"]
        if target_size:
            img = img.resize(target_size, Image.Resampling.LANCZOS)
        elif max_frame_size:
            img = img.copy()
            img.thumbnail(max_frame_size, Image.Resampling.LANCZOS)

        orig_w, orig_h = img.size
        total_raw_area += orig_w * orig_h

        if args.trim:
            img_trimmed, (ox, oy, _, _) = trim_transparent_borders(img)
            tw, th = img_trimmed.size
        else:
            img_trimmed = img
            ox, oy, tw, th = 0, 0, orig_w, orig_h

        total_trimmed_area += tw * th

        if args.dedupe:
            digest = hashlib.sha256(
                f"{tw}x{th}:".encode("utf-8") + img_trimmed.tobytes()
            ).hexdigest()
            key = digest
        else:
            key = f"frame_{idx}"

        if key not in unique_sprites:
            unique_sprites[key] = {
                "key": key,
                "name": item["name"],
                "img": img_trimmed,
                "w": tw,
                "h": th,
            }

        frame_records.append({
            "name": item["name"],
            "key": key,
            "orig_w": orig_w,
            "orig_h": orig_h,
            "offset_x": ox,
            "offset_y": oy,
            "w": tw,
            "h": th,
            "duration_ms": item["duration_ms"],
        })

    if args.trim:
        savings = (1 - (total_trimmed_area / max(1, total_raw_area))) * 100
        print(f"Trim active: reduced frame footprint by {savings:.1f}%")

    sprites_to_pack = list(unique_sprites.values())
    if args.dedupe:
        removed = len(frame_records) - len(sprites_to_pack)
        print(
            f"Deduplication active: {len(frame_records)} frame(s) -> "
            f"{len(sprites_to_pack)} unique ({removed} duplicates skipped)"
        )

    sheets: List[Tuple[List[Dict], int, int]] = []
    if args.columns > 0 or args.grid:
        placed, sw, sh = pack_grid(sprites_to_pack, args.columns, args.padding, args.extrude)
        if args.pot:
            sw, sh = next_power_of_two(sw), next_power_of_two(sh)
        for p in placed:
            p["sheet_idx"] = 0
        sheets.append((placed, sw, sh))
    else:
        remaining = sprites_to_pack.copy()
        while remaining:
            placed, remaining, sw, sh = pack_shelf(
                remaining,
                target_max_size,
                target_max_size,
                args.padding,
                args.extrude,
            )
            if not placed:
                biggest = max(remaining, key=lambda s: max(s["w"], s["h"]))
                print(
                    f"Error: Frame '{biggest['name']}' ({biggest['w']}x{biggest['h']} with extrusion/padding) "
                    f"exceeds max texture limit of {target_max_size}px. Try --max-frame 256x256.",
                    file=sys.stderr,
                )
                return 1
            if args.pot:
                sw, sh = next_power_of_two(sw), next_power_of_two(sh)
            for p in placed:
                p["sheet_idx"] = len(sheets)
            sheets.append((placed, sw, sh))

    print(f"Packed into {len(sheets)} sheet(s).")

    out_base = Path(args.output)
    meta_base = Path(args.metadata)
    out_base.parent.mkdir(parents=True, exist_ok=True)
    meta_base.parent.mkdir(parents=True, exist_ok=True)

    placed_by_key: Dict[str, Dict] = {}
    sheet_files: List[str] = []

    for idx, (placed_sprites, sw, sh) in enumerate(sheets):
        if len(sheets) == 1:
            sheet_img_path = out_base
        else:
            sheet_img_path = out_base.parent / f"{out_base.stem}_{idx + 1}{out_base.suffix}"

        sheet_files.append(sheet_img_path.name)

        canvas = Image.new("RGBA", (sw, sh), (0, 0, 0, 0))
        for p in placed_sprites:
            img_to_paste = p["img"]
            if args.extrude > 0:
                img_to_paste = extrude_edges(img_to_paste, args.extrude)
                paste_x = p["x"] - args.extrude
                paste_y = p["y"] - args.extrude
            else:
                paste_x = p["x"]
                paste_y = p["y"]
            canvas.paste(img_to_paste, (paste_x, paste_y))
            placed_by_key[p["key"]] = p

        canvas.save(sheet_img_path)
        print(f"Saved sheet {idx + 1}/{len(sheets)}: {sheet_img_path} ({sw}x{sh} px)")

        if args.debug_boxes:
            debug_path = sheet_img_path.parent / f"{sheet_img_path.stem}_debug{sheet_img_path.suffix}"
            draw_debug_overlay(canvas, placed_sprites).save(debug_path)
            print(f"Saved debug overlay: {debug_path}")

    resolved_frames: List[Dict] = []
    for rec in frame_records:
        placed_info = placed_by_key[rec["key"]]
        resolved_frames.append({
            "name": rec["name"],
            "sheet_idx": placed_info["sheet_idx"],
            "x": placed_info["x"],
            "y": placed_info["y"],
            "w": rec["w"],
            "h": rec["h"],
            "orig_w": rec["orig_w"],
            "orig_h": rec["orig_h"],
            "offset_x": rec["offset_x"],
            "offset_y": rec["offset_y"],
            "duration_ms": rec["duration_ms"],
        })

    if "json" in formats:
        meta_data = {
            "meta": {
                "app": "spritesheet-packer",
                "version": VERSION,
                "sheets": sheet_files,
                "power_of_two": args.pot,
                "trim_enabled": args.trim,
                "dedupe_enabled": args.dedupe,
                "unique_frames": len(sprites_to_pack),
                "total_frames": len(resolved_frames),
                "extrude_padding": args.extrude,
                "padding": args.padding,
            },
            "sequence": [f["name"] for f in resolved_frames],
            "frames": {
                f["name"]: {
                    "sheet": f["sheet_idx"],
                    "frame": {"x": f["x"], "y": f["y"], "w": f["w"], "h": f["h"]},
                    "spriteSourceSize": {
                        "x": f["offset_x"],
                        "y": f["offset_y"],
                        "w": f["w"],
                        "h": f["h"],
                    },
                    "sourceSize": {"w": f["orig_w"], "h": f["orig_h"]},
                    **({"duration": f["duration_ms"]} if f["duration_ms"] is not None else {}),
                }
                for f in resolved_frames
            },
        }
        meta_base.write_text(json.dumps(meta_data, indent=2), encoding="utf-8")
        print(f"Saved JSON metadata: {meta_base}")

    if "roblox" in formats:
        luau_path = meta_base.with_suffix(".luau")
        luau_path.write_text(generate_luau_module(sheet_files, resolved_frames), encoding="utf-8")
        print(f"Saved Roblox Luau module: {luau_path}")

    if "css" in formats:
        css_path = meta_base.with_suffix(".css")
        css_path.write_text(generate_css(sheet_files, resolved_frames), encoding="utf-8")
        print(f"Saved CSS stylesheet: {css_path}")

    if "godot" in formats:
        tres_path = meta_base.with_suffix(".tres")
        tres_path.write_text(generate_godot_tres(sheet_files, resolved_frames), encoding="utf-8")
        print(f"Saved Godot 4 SpriteFrames: {tres_path}")

    if args.preview:
        preview_path = out_base.parent / f"{out_base.stem}_preview.html"
        preview_path.write_text(
            generate_preview_html(sheet_files, resolved_frames, out_base.stem),
            encoding="utf-8",
        )
        print(f"Saved HTML5 preview: {preview_path}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
