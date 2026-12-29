#!/usr/bin/env python3
"""Remove machine-local source paths from generated netlist metadata only."""
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/'hardware/esp32-cc1101-multiband.xml'
path.write_text(path.read_text().replace(str(ROOT)+'/', ''))
