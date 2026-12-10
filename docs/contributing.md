# Contributing

## Setup

```bat
git clone https://github.com/Tabor-Electronics/proteus-driver.git
cd proteus-driver
conda activate proteus
pip install -e ".[lan,dev,docs]"
```

## Adding a feature

1. **Find the commands.** Search [scpi_map.csv](https://github.com/Tabor-Electronics/proteus-driver/blob/main/docs/scpi_map.csv),
   or run `CMD.search("NCO")` in Python, then check the spelling against the Proteus manual.
2. **Write it** in the module it belongs to (`instrument.py`, `afg.py`, `rf.py`,
   `digitizer.py`), or a new module for a large area. Hold `inst.lock` for any multi-command
   sequence and check each command with `:SYST:ERR?` (see `afg._check`).
3. **Make it run on the simulator.** Extend `transport/simulated.py` if the simulator needs to
   understand new commands. Everything must work with `Proteus.connect("sim")`.
4. **Test it** in `tests/`: assert the exact command sequence (`p.t.history`) and, where it
   makes sense, a loopback result. Data the driver computes (waveforms, tables) gets a simple
   per-sample reference implementation in `tests/reference/` and a bit-exact test.
5. **Document it:** a docstring with an example (it runs as a test), and a guide section if
   users need to know about it. Mark any hardware fact as confirmed or to confirm in
   [hardware rules](hardware-rules.md).
6. Run the checks below, then open a pull request.

## Checks

```bat
ruff check .
pytest
mkdocs build --strict
```

`pytest` also runs the examples in the docstrings and every simulator example in these pages.
GitHub runs the same three on every push and pull request: the tests on Python 3.10 and 3.12,
the docs build on 3.12 (build the docs with Python 3.11 or newer).

## Rules

- Never commit Wave Design Studio source code or binaries, or names from its internals
  (classes, methods, files). Describe behaviour in terms of SCPI.
- Never modify or redistribute `TEPAdmin.dll`. It is installed by Tabor's Proteus driver.
- Tests never need hardware or a network.
- Record anything confirmed on hardware, with model and firmware, in
  [hardware and WDS notes](wds-notes.md).
- Change the API carefully: Proteus Studio and gr-proteus depend on it. Note every change in
  the [changelog](changelog.md), and bump the minor version for anything that breaks callers.
