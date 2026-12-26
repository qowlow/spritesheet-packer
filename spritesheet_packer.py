#!/usr/bin/env python3
"""
spritesheet_packer.py - Production-grade sprite sheet packer with trimming,
shelf bin-packing, Roblox multi-sheet support, and Luau metadata generation.
"""

import os
import re
import sys
import json
import math
import argparse
from pathlib import Path
from PIL import Image

VERSION = "1.1.0"

def natural_sort_key(s: str):
    """Sort strings containing numbers naturally (e.g. frame2 before frame10)."""
    return [int(text) if text.isdigit() else text.lower() for text in re.split(r'(\d+)', s)]

def trim_transparent_borders(img: Image.Image):
    """
    Trims fully transparent edges from an image.
    Returns: (trimmed_img, (offset_x, offset_y, orig_w, orig_h))
    """
    if img.mode != 'RGBA':
        img = img.convert('RGBA')
    
    bbox = img.getbbox()  # (left, upper, right, lower)
    if not bbox:
        # Entirely transparent image, keep 1x1 pixel to avoid crash
        return img.crop((0, 0, 1, 1)), (0, 0, img.width, img.height)
    
    left, top, right, bottom = bbox
    trimmed = img.crop((left, top, right, bottom))
    return trimmed, (left, top, img.width, img.height)

def extrude_edges(img: Image.Image, amount: int) -> Image.Image:
    """Extrudes boundary pixels by amount to prevent bilinear bleeding seams."""
    if amount <= 0:
        return img
    w, h = img.size
    new_w, new_h = w + 2 * amount, h + 2 * amount
    ext_img = Image.new('RGBA', (new_w, new_h), (0, 0, 0, 0))
    ext_img.paste(img, (amount, amount))
    
    # Repeat edges
    for i in range(amount):
        # Top edge
        top_strip = ext_img.crop((amount, amount, amount + w, amount + 1))
        ext_img.paste(top_strip, (amount, i))
        # Bottom edge
        bot_strip = ext_img.crop((amount, amount + h - 1, amount + w, amount + h))
        ext_img.paste(bot_strip, (amount, amount + h + i))
        # Left edge
        left_strip = ext_img.crop((amount, amount, amount + 1, amount + h))
        ext_img.paste(left_strip, (i, amount))
        # Right edge
        right_strip = ext_img.crop((amount + w - 1, amount, amount + w, amount + h))
        ext_img.paste(right_strip, (amount + w + i, amount))

    # Corners
    ext_img.paste(img.crop((0, 0, 1, 1)).resize((amount, amount)), (0, 0))
    ext_img.paste(img.crop((w-1, 0, w, 1)).resize((amount, amount)), (amount + w, 0))
    ext_img.paste(img.crop((0, h-1, 1, h)).resize((amount, amount)), (0, amount + h))
    ext_img.paste(img.crop((w-1, h-1, w, h)).resize((amount, amount)), (amount + w, amount + h))
    
    return ext_img

def pack_shelf(sprites, max_width, max_height, padding, extrude):
    """
    Shelf packing algorithm (Height-Descending).
    sprites: list of dicts: {'name', 'img', 'orig_w', 'orig_h', 'offset_x', 'offset_y', 'w', 'h'}
    Returns: (packed_sprites, unplaced_sprites, sheet_w, sheet_h)
    """
    # Sort by height descending, then width descending
    sprites_sorted = sorted(sprites, key=lambda s: (s['h'] + 2 * extrude, s['w'] + 2 * extrude), reverse=True)
    
    placed = []
    unplaced = []
    
    current_x = padding
    current_y = padding
    shelf_height = 0
    sheet_w = 0
    sheet_h = 0
    
    for s in sprites_sorted:
        total_w = s['w'] + 2 * extrude
        total_h = s['h'] + 2 * extrude
        
        # Check if item fits in current shelf
        if current_x + total_w + padding > max_width:
            # Move to next shelf
            current_x = padding
            current_y += shelf_height + padding
            shelf_height = 0
            
        # Check if next shelf exceeds sheet height
        if current_y + total_h + padding > max_height:
            unplaced.append(s)
            continue
            
        s_placed = s.copy()
        s_placed['x'] = current_x + extrude
        s_placed['y'] = current_y + extrude
        placed.append(s_placed)
        
        current_x += total_w + padding
        shelf_height = max(shelf_height, total_h)
        sheet_w = max(sheet_w, current_x)
        sheet_h = max(sheet_h, current_y + shelf_height + padding)
        
    return placed, unplaced, max(sheet_w, padding * 2), max(sheet_h, padding * 2)

def pack_grid(sprites, columns, padding, extrude):
    """Packs sprites into an even grid layout."""
    if not sprites:
        return [], 0, 0
    
    max_w = max(s['w'] for s in sprites)
    max_h = max(s['h'] for s in sprites)
    cell_w = max_w + 2 * extrude
    cell_h = max_h + 2 * extrude
    
    num_sprites = len(sprites)
    cols = columns if columns > 0 else math.ceil(math.sqrt(num_sprites))
    rows = math.ceil(num_sprites / cols)
    
    sheet_w = padding + cols * (cell_w + padding)
    sheet_h = padding + rows * (cell_h + padding)
    
    placed = []
    for idx, s in enumerate(sprites):
        c = idx % cols
        r = idx // cols
        s_placed = s.copy()
        s_placed['x'] = padding + c * (cell_w + padding) + extrude + (max_w - s['w']) // 2
        s_placed['y'] = padding + r * (cell_h + padding) + extrude + (max_h - s['h']) // 2
        placed.append(s_placed)
        
    return placed, sheet_w, sheet_h

def generate_luau_module(sheet_files, all_packed_frames, output_name):
    """Generates a Roblox Luau ModuleScript string."""
    lua_sheets = ",\n\t".join([f'"{f}"' for f in sheet_files])
    
    frames_lua = []
    for f in all_packed_frames:
        frame_str = (
            f'\t["{f["name"]}"] = {{\n'
            f'\t\tsheet = {f["sheet_idx"] + 1},\n'
            f'\t\tx = {f["x"]}, y = {f["y"]}, w = {f["w"]}, h = {f["h"]},\n'
            f'\t\torig_w = {f["orig_w"]}, orig_h = {f["orig_h"]},\n'
            f'\t\toff_x = {f["offset_x"]}, off_y = {f["offset_y"]}\n'
            f'\t}}'
        )
        frames_lua.append(frame_str)
    
    frames_block = ",\n".join(frames_lua)
    
    return f"""--!strict
-- SpriteAnimator.luau generated by spritesheet-packer v{VERSION}
-- Attach to an ImageLabel or BillboardGui to play frame animations.

local SpriteAnimator = {{}}
SpriteAnimator.__index = SpriteAnimator

SpriteAnimator.Sheets = {{
\t{lua_sheets}
}}

SpriteAnimator.Frames = {{
{frames_block}
}}

type AnimationConfig = {{
\tFPS: number?,
\tLoop: boolean?,
\tOnComplete: (() -> ())?,
}}

function SpriteAnimator.new(imageLabel: ImageLabel, frameSequence: {{string}}, config: AnimationConfig?)
\tlocal self = setmetatable({{}}, SpriteAnimator)
\tself.ImageLabel = imageLabel
\tself.Sequence = frameSequence
\tself.FPS = config and config.FPS or 15
\tself.Loop = if config and config.Loop ~= nil then config.Loop else true
\tself.OnComplete = config and config.OnComplete
\tself.CurrentIndex = 1
\tself.Playing = false
\tself._elapsed = 0
\t
\treturn self
end

function SpriteAnimator:SetFrame(frameName: string)
\tlocal info = SpriteAnimator.Frames[frameName]
\tif not info then return end
\t
\tlocal sheetName = SpriteAnimator.Sheets[info.sheet]
\tself.ImageLabel.Image = "rbxassetid://" .. (sheetName:gsub("%D", "") or sheetName)
\tself.ImageLabel.ImageRectOffset = Vector2.new(info.x, info.y)
\tself.ImageLabel.ImageRectSize = Vector2.new(info.w, info.h)
\t
\t-- Scale compensation for trimmed frames
\tif info.off_x > 0 or info.off_y > 0 or info.w < info.orig_w or info.h < info.orig_h then
\t\t-- Optional: Adjust Size/Position if your UI requires pivot alignment
\tend
end

function SpriteAnimator:Play()
\tif self.Playing then return end
\tself.Playing = true
\tself._elapsed = 0
\t
\tlocal runService = game:GetService("RunService")
\tself._connection = runService.Heartbeat:Connect(function(dt)
\t\tif not self.Playing then return end
\t\tself._elapsed += dt
\t\tlocal frameDuration = 1 / self.FPS
\t\t
\t\tif self._elapsed >= frameDuration then
\t\t\tself._elapsed -= frameDuration
\t\t\tself.CurrentIndex += 1
\t\t\t
\t\t\tif self.CurrentIndex > #self.Sequence then
\t\t\t\tif self.Loop then
\t\t\t\t\tself.CurrentIndex = 1
\t\t\t\telse
\t\t\t\t\tself:Stop()
\t\t\t\t\tif self.OnComplete then self.OnComplete() end
\t\t\t\t\treturn
\t\t\t\tend
\t\t\tend
\t\t\tself:SetFrame(self.Sequence[self.CurrentIndex])
\t\tend
\tend)
\t
\tself:SetFrame(self.Sequence[self.CurrentIndex])
end

function SpriteAnimator:Stop()
\tself.Playing = false
\tif self._connection then
\t\tself._connection:Disconnect()
\t\tself._connection = nil
\tend
end

return SpriteAnimator
"""

def main():
    parser = argparse.ArgumentParser(
        description=f"spritesheet-packer v{VERSION} - High-performance sprite sheet packer for game developers.",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("input_dir", type=str, help="Directory containing source image frames.")
    parser.add_argument("-o", "--output", type=str, default="spritesheet.png", help="Output spritesheet image path (e.g., sheet.png).")
    parser.add_argument("-m", "--metadata", type=str, default="spritesheet.json", help="Output JSON metadata path.")
    parser.add_argument("-p", "--padding", type=int, default=2, help="Padding between sprite frames in pixels.")
    parser.add_argument("-e", "--extrude", type=int, default=0, help="Extrude edge pixels by N px to prevent bleeding.")
    parser.add_argument("-t", "--trim", action="store_true", help="Trim transparent margins from frames.")
    parser.add_argument("-c", "--columns", type=int, default=0, help="Force fixed grid column count (disables shelf-packing).")
    parser.add_argument("--grid", action="store_true", help="Force uniform grid packing instead of shelf bin-packing.")
    parser.add_argument("--resize", type=str, help="Resize frames to WxH (e.g. 128x128) before packing.")
    parser.add_argument("--roblox", action="store_true", help="Roblox target: enforces 1024x1024 max, multi-sheet split, generates Luau module.")
    parser.add_argument("--max-size", type=int, default=2048, help="Max sheet size (width/height). Defaults to 1024 if --roblox is active.")
    
    args = parser.parse_args()
    
    input_path = Path(args.input_dir)
    if not input_path.is_dir():
        print(f"Error: Input directory '{args.input_dir}' does not exist.", file=sys.stderr)
        sys.exit(1)
        
    supported_exts = {".png", ".webp", ".jpg", ".jpeg"}
    image_files = [f for f in input_path.iterdir() if f.suffix.lower() in supported_exts]
    image_files.sort(key=lambda f: natural_sort_key(f.name))
    
    if not image_files:
        print(f"No valid images found in '{args.input_dir}'", file=sys.stderr)
        sys.exit(1)
        
    target_max_size = 1024 if args.roblox else args.max_size
    
    target_size = None
    if args.resize:
        match = re.match(r'^(\d+)x(\d+)$', args.resize.strip().lower())
        if match:
            target_size = (int(match.group(1)), int(match.group(2)))
        else:
            print("Error: --resize must be in format WxH (e.g. 128x128)", file=sys.stderr)
            sys.exit(1)
            
    print(f"Processing {len(image_files)} frames from '{args.input_dir}'...")
    
    # Process frames
    sprites = []
    total_raw_area = 0
    total_trimmed_area = 0
    
    for f_path in image_files:
        try:
            img = Image.open(f_path)
            if img.mode != 'RGBA':
                img = img.convert('RGBA')
                
            orig_w, orig_h = img.size
            total_raw_area += orig_w * orig_h
            
            if target_size:
                img = img.resize(target_size, Image.Resampling.LANCZOS)
                orig_w, orig_h = target_size
                
            if args.trim:
                img_trimmed, (ox, oy, tw, th) = trim_transparent_borders(img)
                total_trimmed_area += tw * th
            else:
                img_trimmed = img
                ox, oy, tw, th = 0, 0, orig_w, orig_h
                total_trimmed_area += orig_w * orig_h
                
            sprites.append({
                'name': f_path.stem,
                'img': img_trimmed,
                'orig_w': orig_w,
                'orig_h': orig_h,
                'offset_x': ox,
                'offset_y': oy,
                'w': tw,
                'h': th
            })
        except Exception as e:
            print(f"Warning: Failed to process {f_path.name}: {e}", file=sys.stderr)

    if not sprites:
        print("No valid frames could be loaded.", file=sys.stderr)
        sys.exit(1)
        
    if args.trim:
        savings = (1 - (total_trimmed_area / max(1, total_raw_area))) * 100
        print(f"Trim active: reduced frame footprint by {savings:.1f}%")
        
    sheets = []
    
    if args.columns > 0 or args.grid:
        # Uniform grid packing (single sheet)
        placed, sw, sh = pack_grid(sprites, args.columns, args.padding, args.extrude)
        for p in placed:
            p['sheet_idx'] = 0
        sheets.append((placed, sw, sh))
    else:
        # Shelf bin-packing (multi-sheet capable)
        remaining_sprites = sprites.copy()
        while remaining_sprites:
            placed, remaining_sprites, sw, sh = pack_shelf(
                remaining_sprites, 
                target_max_size, 
                target_max_size, 
                args.padding, 
                args.extrude
            )
            if not placed:
                # If even a single sprite can't fit into the max sheet dimensions
                biggest = max(remaining_sprites, key=lambda s: s['w'])
                print(f"Error: Frame '{biggest['name']}' ({biggest['w']}x{biggest['h']} with extrusion/padding) exceeds max texture limit of {target_max_size}px.", file=sys.stderr)
                sys.exit(1)
            for p in placed:
                p['sheet_idx'] = len(sheets)
            sheets.append((placed, sw, sh))
            
    print(f"Packed into {len(sheets)} sheet(s).")
    
    out_base = Path(args.output)
    meta_base = Path(args.metadata)
    
    all_packed_frames = []
    sheet_files = []
    
    for idx, (placed_sprites, sw, sh) in enumerate(sheets):
        # Determine name
        if len(sheets) == 1:
            sheet_img_path = out_base
        else:
            sheet_img_path = out_base.parent / f"{out_base.stem}_{idx + 1}{out_base.suffix}"
            
        sheet_files.append(sheet_img_path.name)
        
        # Create output canvas
        canvas = Image.new('RGBA', (sw, sh), (0, 0, 0, 0))
        for p in placed_sprites:
            img_to_paste = p['img']
            if args.extrude > 0:
                img_to_paste = extrude_edges(img_to_paste, args.extrude)
                paste_x = p['x'] - args.extrude
                paste_y = p['y'] - args.extrude
            else:
                paste_x = p['x']
                paste_y = p['y']
            canvas.paste(img_to_paste, (paste_x, paste_y))
            
            all_packed_frames.append(p)
            
        canvas.save(sheet_img_path)
        print(f"Saved sheet {idx + 1}/{len(sheets)}: {sheet_img_path} ({sw}x{sh} px)")
        
    # Build metadata
    meta_data = {
        "meta": {
            "app": "spritesheet-packer",
            "version": VERSION,
            "sheets": sheet_files,
            "trim_enabled": args.trim,
            "extrude_padding": args.extrude,
            "padding": args.padding
        },
        "frames": {
            p['name']: {
                "sheet": p['sheet_idx'],
                "frame": {"x": p['x'], "y": p['y'], "w": p['w'], "h": p['h']},
                "spriteSourceSize": {"x": p['offset_x'], "y": p['offset_y'], "w": p['w'], "h": p['h']},
                "sourceSize": {"w": p['orig_w'], "h": p['orig_h']}
            } for p in all_packed_frames
        }
    }
    
    with open(meta_base, 'w') as f:
        json.dump(meta_data, f, indent=2)
    print(f"Saved metadata: {meta_base}")
    
    # Generate Roblox Luau Module if requested
    if args.roblox:
        luau_path = meta_base.with_suffix('.luau')
        luau_code = generate_luau_module(sheet_files, all_packed_frames, luau_path.name)
        with open(luau_path, 'w') as f:
            f.write(luau_code)
        print(f"Saved Roblox Luau module: {luau_path}")

if __name__ == "__main__":
    main()
