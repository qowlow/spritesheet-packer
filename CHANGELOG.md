# Changelog

All notable changes to `spritesheet-packer` will be documented in this file.

## [1.2.0] - 2026-12-26

### Added
- Animated `.gif` and `.webp` input support with per-frame timing extraction.
- Frame deduplication (`--dedupe` / `-d`) using SHA-256 pixel hashing to avoid drawing duplicate frames twice.
- Multi-engine metadata exporters via `--format` (`json`, `roblox`, `godot`, `css`, `all`).
- Sprite sheet grid unpacker (`--unpack`) with `--cell-size`, `--columns`/`--rows`, `--trim`, and `--skip-empty`.
- Upgraded `SpriteAnimator.luau` with `DefaultSequence`, native GIF frame duration playback, and `Pause`/`Resume`/`Destroy` methods.
- Packaging via `pyproject.toml` (`spritesheet-packer` CLI entry point), `pytest` test suite, and GitHub Actions CI.

### Fixed
- Preserved chronological/natural frame order in metadata and Luau sequences even when using height-descending shelf packing.

## [1.1.1] - 2026-12-26

### Fixed
- Fixed alpha trimming to compute bounding box from the alpha channel and calculate trim savings after resizing.
- Added shelf-packing guard for single frames exceeding max sheet dimensions.

## [1.1.0] - 2026-12-26

### Added
- Height-descending shelf bin-packing with automatic multi-sheet splitting.
- Alpha margin trimming (`--trim`), edge extrusion (`--extrude`), resizing (`--resize`), and natural alphanumeric sorting.
- Roblox target mode (`--roblox`) enforcing 1024x1024 caps and generating `SpriteAnimator.luau`.

## [1.0.0] - 2026-12-25

### Added
- Initial release with uniform grid sprite sheet packing and JSON coordinate export.
