# open-smc2

Clean-room, zero-dependency, Python 3.11+ stdlib-only offline inspector for Omron Sysmac Studio (`.smc2`) projects.

> **Status:** Wave 0 initialization (`0.1.0-dev`). Core parsers, CLI commands, exporters, and bilingual documentation (`README.es.md`) are coming in upcoming milestones (`OS1`–`OS3`).

## Companion Projects

`open-smc2` is part of the clean-room PLC project inspection family alongside:
- `open-zap` (Siemens TIA Portal `.zap*` / `.ap*` archives)
- `open-awl` (Siemens STEP 7 `.s7p` / `.awl` projects)
- `smc2-3d-viewer` (3D visualization of Omron Sysmac projects)

## Format Documentation

See [`docs/SMC2_FORMAT.md`](docs/SMC2_FORMAT.md) for the clean-room `.smc2` format notes.

## Development

```bash
pip install -e ".[dev]"
python -m compileall -q src tests
pytest -q
open-smc2 --version
```

## License

MIT — see [`LICENSE`](LICENSE).
