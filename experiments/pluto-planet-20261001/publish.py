"""The Pluto experiment's publisher, now the engine's sandbox.manual_world.

Kept so the commands recorded in this and later experiments' READMEs still run; --edits
defaults to edits.yaml beside this script.

    PYTHONPATH=. python experiments/pluto-planet-20261001/publish.py --reference data/live-worlds/pluto-wiki-reference-20261001 --check
"""
from pathlib import Path

from sandbox.manual_world import main

if __name__ == '__main__':
    main(Path(__file__).with_name('edits.yaml'))
