import json
from pathlib import Path
from PIL import Image, ImageDraw

import spritesheet_packer as sp


def _make_sprite(size=(64, 64), box=(16, 16, 48, 48), color=(255, 0, 0, 255)) -> Image.Image:
    img = Image.new("RGBA", size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.rectangle(box, fill=color)
    return img


def test_natural_sort():
    names = ["frame10.png", "frame2.png", "frame1.png", "frame20.png"]
    assert sorted(names, key=sp.natural_sort_key) == [
        "frame1.png",
        "frame2.png",
        "frame10.png",
        "frame20.png",
    ]


def test_trim_transparent_borders():
    img = _make_sprite(size=(64, 64), box=(10, 20, 29, 49))
    trimmed, (ox, oy, orig_w, orig_h) = sp.trim_transparent_borders(img)
    assert trimmed.size == (20, 30)
    assert (ox, oy, orig_w, orig_h) == (10, 20, 64, 64)


def test_trim_fully_transparent_image_is_safe():
    empty = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    trimmed, (ox, oy, orig_w, orig_h) = sp.trim_transparent_borders(empty)
    assert trimmed.size == (1, 1)
    assert (ox, oy, orig_w, orig_h) == (0, 0, 32, 32)


def test_extrude_edges():
    img = Image.new("RGBA", (4, 4), (10, 20, 30, 255))
    extruded = sp.extrude_edges(img, 2)
    assert extruded.size == (8, 8)
    assert extruded.getpixel((0, 0)) == (10, 20, 30, 255)
    assert extruded.getpixel((7, 7)) == (10, 20, 30, 255)


def test_shelf_multisheet_split(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    for i in range(5):
        _make_sprite(size=(100, 100), box=(0, 0, 99, 99), color=(i * 40, 100, 200, 255)).save(
            frames_dir / f"icon{i + 1}.png"
        )

    out_img = tmp_path / "sheet.png"
    out_meta = tmp_path / "sheet.json"
    code = sp.main([str(frames_dir), "-o", str(out_img), "-m", str(out_meta), "--max-size", "220", "-p", "4"])

    assert code == 0
    assert (tmp_path / "sheet_1.png").exists()
    assert (tmp_path / "sheet_2.png").exists()
    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert len(meta["meta"]["sheets"]) == 2
    assert meta["sequence"] == ["icon1", "icon2", "icon3", "icon4", "icon5"]


def test_dedupe_reduces_unique_frames(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    same = _make_sprite(size=(32, 32), box=(4, 4, 27, 27), color=(0, 255, 0, 255))
    diff = _make_sprite(size=(32, 32), box=(4, 4, 27, 27), color=(0, 0, 255, 255))

    same.save(frames_dir / "f1.png")
    same.save(frames_dir / "f2.png")
    diff.save(frames_dir / "f3.png")
    same.save(frames_dir / "f4.png")

    out_img = tmp_path / "sheet.png"
    out_meta = tmp_path / "sheet.json"
    code = sp.main([str(frames_dir), "-o", str(out_img), "-m", str(out_meta), "--dedupe", "--trim"])

    assert code == 0
    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    assert meta["meta"]["total_frames"] == 4
    assert meta["meta"]["unique_frames"] == 2
    assert meta["frames"]["f1"]["frame"] == meta["frames"]["f2"]["frame"]
    assert meta["frames"]["f1"]["frame"] == meta["frames"]["f4"]["frame"]
    assert meta["frames"]["f1"]["frame"] != meta["frames"]["f3"]["frame"]


def test_gif_to_roblox_pipeline(tmp_path: Path):
    gif_path = tmp_path / "spin.gif"
    f1 = Image.new("RGBA", (40, 40), (255, 0, 0, 255))
    f2 = Image.new("RGBA", (40, 40), (0, 255, 0, 255))
    f3 = Image.new("RGBA", (40, 40), (255, 0, 0, 255))
    f1.save(gif_path, save_all=True, append_images=[f2, f3], duration=[80, 120, 80], loop=0)

    out_img = tmp_path / "spin_sheet.png"
    out_meta = tmp_path / "spin_sheet.json"
    code = sp.main([str(gif_path), "-o", str(out_img), "-m", str(out_meta), "--roblox", "--dedupe"])

    assert code == 0
    assert out_img.exists()
    luau_path = tmp_path / "spin_sheet.luau"
    assert luau_path.exists()
    luau_text = luau_path.read_text(encoding="utf-8")
    assert "SpriteAnimator.DefaultSequence" in luau_text
    assert "spin_01" in luau_text
    assert "duration =" in luau_text


def test_multi_format_exports_css_and_godot(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    _make_sprite(size=(32, 32), color=(255, 128, 0, 255)).save(frames_dir / "coin 1.png")
    _make_sprite(size=(32, 32), color=(128, 255, 0, 255)).save(frames_dir / "coin 2.png")

    out_img = tmp_path / "atlas.png"
    out_meta = tmp_path / "atlas.json"
    code = sp.main([str(frames_dir), "-o", str(out_img), "-m", str(out_meta), "--format", "all"])

    assert code == 0
    assert (tmp_path / "atlas.json").exists()
    assert (tmp_path / "atlas.luau").exists()
    assert (tmp_path / "atlas.css").exists()
    assert (tmp_path / "atlas.tres").exists()
    assert ".sprite-coin-1" in (tmp_path / "atlas.css").read_text(encoding="utf-8")
    assert 'type="SpriteFrames"' in (tmp_path / "atlas.tres").read_text(encoding="utf-8")


def test_unpack_sheet(tmp_path: Path):
    sheet = Image.new("RGBA", (64, 32), (0, 0, 0, 0))
    ImageDraw.Draw(sheet).rectangle((4, 4, 27, 27), fill=(255, 0, 0, 255))
    sheet_path = tmp_path / "grid.png"
    sheet.save(sheet_path)

    out_dir = tmp_path / "sliced"
    code = sp.main([
        str(sheet_path),
        "--unpack",
        "--cell-size", "32x32",
        "--skip-empty",
        "--trim",
        "-o", str(out_dir),
    ])

    assert code == 0
    files = list(out_dir.glob("*.png"))
    assert len(files) == 1
    with Image.open(files[0]) as unpacked:
        assert unpacked.size == (24, 24)


def test_power_of_two_and_max_frame_preserves_aspect_ratio(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    Image.new("RGBA", (400, 200), (255, 100, 50, 255)).save(frames_dir / "wide_logo.png")

    out_img = tmp_path / "logo_sheet.png"
    out_meta = tmp_path / "logo_sheet.json"
    code = sp.main([
        str(frames_dir),
        "-o", str(out_img),
        "-m", str(out_meta),
        "--max-frame", "100x100",
        "--pot",
    ])

    assert code == 0
    meta = json.loads(out_meta.read_text(encoding="utf-8"))
    frame = meta["frames"]["wide_logo"]["frame"]
    assert (frame["w"], frame["h"]) == (100, 50)
    with Image.open(out_img) as packed:
        assert packed.size == (128, 64)


def test_preview_html_and_debug_boxes(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    _make_sprite(size=(48, 48), color=(255, 0, 0, 255)).save(frames_dir / "f1.png")
    _make_sprite(size=(48, 48), color=(0, 255, 0, 255)).save(frames_dir / "f2.png")

    out_img = tmp_path / "hero.png"
    out_meta = tmp_path / "hero.json"
    code = sp.main([
        str(frames_dir),
        "-o", str(out_img),
        "-m", str(out_meta),
        "--preview",
        "--debug-boxes",
    ])

    assert code == 0
    preview_html = tmp_path / "hero_preview.html"
    debug_png = tmp_path / "hero_debug.png"
    assert preview_html.exists()
    assert debug_png.exists()
    assert "hero.png" in preview_html.read_text(encoding="utf-8")
    with Image.open(out_img) as main_img, Image.open(debug_png) as dbg_img:
        assert main_img.size == dbg_img.size


def test_json_config_file_loading(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    frames_dir.mkdir()
    _make_sprite(size=(64, 64), box=(8, 8, 55, 55)).save(frames_dir / "a.png")

    out_img = tmp_path / "cfg_sheet.png"
    out_meta = tmp_path / "cfg_sheet.json"
    cfg_path = tmp_path / "packer.json"
    cfg_path.write_text(json.dumps({
        "input-path": str(frames_dir),
        "output": str(out_img),
        "metadata": str(out_meta),
        "trim": True,
        "pot": True,
        "format": ["json", "css"],
    }), encoding="utf-8")

    code = sp.main(["--config", str(cfg_path)])

    assert code == 0
    assert out_img.exists()
    assert (tmp_path / "cfg_sheet.css").exists()
    with Image.open(out_img) as packed:
        assert packed.size == (64, 64)
