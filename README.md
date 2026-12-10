# proteus-driver

Python driver for the **Tabor Proteus** AWG / AWT: connection (LAN, `TEPAdmin.dll`, or a
built-in simulator), SCPI, direct and IQ playback, capture, and the signal building and
analysis around them.

**Documentation: https://tabor-electronics.github.io/proteus-driver/**

```python
from proteus_driver import Proteus, afg

with Proteus.connect("sim") as p:                       # or "lan", host="192.168.1.50"
    plan = afg.plan_for(1e9, 9e9)                       # 1 GHz at a 9 GS/s DAC clock
    afg.play(p, 1, "sine", 9e9, plan.length, plan.cycles)
```

Used by [Proteus Studio](https://github.com/Tabor-Electronics/proteus-studio) (GUI and AI
assistant) and [gr-proteus](https://github.com/Tabor-Electronics/gr-proteus) (GNU Radio
blocks).

## Install

In an Anaconda Prompt, first make an environment:

```bat
conda create -n proteus python=3.12 -y
conda activate proteus
```

**To use it** (no clone needed), install straight from GitHub:

```bat
pip install "proteus-driver[lan] @ git+https://github.com/Tabor-Electronics/proteus-driver"
```

**To work on it**, clone it and install it editable, so your changes take effect at once:

```bat
cd %USERPROFILE%\PycharmProjects
git clone https://github.com/Tabor-Electronics/proteus-driver.git
pip install -e "proteus-driver[lan,dev]"
```

After `git pull` in a cloned repo, nothing needs reinstalling: editable installs (`-e`) run
the code in place. The one exception is a change of version number in `pyproject.toml`: then run
`pip install -e .` in that repo again so pip sees the new version.

The packages aren't on PyPI yet, so a plain `pip install proteus-driver` doesn't work yet.
Publishing there (and then on conda-forge) is planned; these commands will get shorter then.

Extras: `lan` (network), `dll` (TEPAdmin.dll on Windows), `dev` (tests and lint), `docs`
(building the documentation).

## What's inside

```
instrument.py       Proteus, Channel: connection and the high-level API
afg.py, waveplan.py direct mode: standard waveforms at a frequency, any samples to the DAC
rf.py               IQ mode: VSG (DUC playback), IQReceiver (DDC capture)
digitizer.py        real-sample capture with the 12-bit ADC
modulation.py       QPSK..128QAM with RRC/RC/Gaussian filtering
analog.py, pulse.py tones, AM/FM/PM; pulses and chirps; with their analysis
signals.py          build_signal(): every signal type by name
impairments.py      noise, spurs, IQ imbalance, offsets, phase noise
vsa.py              EVM, MER, frequency error, IQ offset and imbalance
standard_waves.py   waveforms matching Wave Design Studio sample for sample
commands/, generated.py   all 989 SCPI command keys, and a generated API over them
transport/          lan | dll | sim, and LAN discovery
```

## Tests and docs

```bat
pytest                 # no hardware needed; also runs the documentation's examples
ruff check .
mkdocs serve           # docs at http://127.0.0.1:8000 (needs the docs extra)
```

See [CONTRIBUTING.md](CONTRIBUTING.md). Licence: MIT.
