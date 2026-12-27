---

## File 7: `CHANGELOG.md` (Replace Existing File)

```markdown
# Changelog

All notable changes to `spritesheet-packer` will be documented in this file.

## [1.3.0] - 2026-12-27

### Added
- Interactive HTML5 canvas animation preview (`--preview`) with Play/Pause, FPS slider, zoom, frame scrubber, and checkerboard background toggle.
- Aspect-ratio-preserving proportional downscaling (`--max-frame WxH`) for high-res icons and wide logos.
- GPU-friendly power-of-two canvas sizing (`--pot` / `--power-of-two`).
- Debug bounding-box and frame-label overlay generator (`--debug-boxes`).
- Reusable project config file support (`--config packer.json` or `.toml` on Python 3.11+).
- Contributor guidelines (`CONTRIBUTING.md`), GitHub issue templates, and 3 new unit tests (12 total).

## [1.2.0] - 2026-12-26

### Added
- Animated `.gif` and `.webp` input support with per-frame timing extraction.
- Frame deduplication (`--dedupe` / `-d`) using SHA-256 pixel hashing.
- Multi-engine metadata exporters via `--format` (`json`, `roblox`, `godot`, `css`, `all`).
- Sprite sheet grid unpacker (`--unpack`) with `--cell-size`, `--columns`/`--rows`, `--trim`, and `--skip-empty`.
- Upgraded `SpriteAnimator.luau` with `DefaultSequence`, native GIF timing, and `Pause`/`Resume`/`Destroy`.
- Packaging via `pyproject.toml`, `pytest` test suite, and GitHub Actions CI.

## [1.1.1] - 2026-12-26

### Fixed
- Computed alpha bounding box from the alpha channel and calculated trim savings post-resize.
- Added shelf-packing guard for single frames exceeding max sheet dimensions.

## [1.1.0] - 2026-12-26

### Added
- Height-descending shelf bin-packing with automatic multi-sheet splitting.
- Alpha margin trimming (`--trim`), edge extrusion (`--extrude`), resizing (`--resize`), and natural sorting.
- Roblox target mode (`--roblox`) enforcing 1024x1024 caps and generating `SpriteAnimator.luau`.

## [1.0.0] - 2026-12-25

### Added
- Initial release with uniform grid sprite sheet packing and JSON coordinate export.
