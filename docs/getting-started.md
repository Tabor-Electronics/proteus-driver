# Getting started

## Install

The driver needs Python 3.10 or newer and NumPy. With Anaconda, in an **Anaconda Prompt**,
first make an environment:

```bat
conda create -n proteus python=3.12 -y
conda activate proteus
```

**To use the driver** (no clone needed), install it straight from GitHub:

```bat
pip install "proteus-driver[lan] @ git+https://github.com/Tabor-Electronics/proteus-driver"
```

**To work on the driver**, or to run its tests, clone it and install it editable:

```bat
cd %USERPROFILE%\PycharmProjects
git clone https://github.com/Tabor-Electronics/proteus-driver.git
pip install -e "proteus-driver[lan,dev]"
```

!!! note "Updating"
    After `git pull` in a cloned repo, nothing needs reinstalling: editable installs (`-e`) run
    the code in place. The one exception is a change of version number in `pyproject.toml`: then run
    `pip install -e .` in that repo again so pip sees the new version.

!!! note "PyPI"
    The packages aren't on PyPI yet, so a plain `pip install proteus-driver` doesn't work yet.
    Publishing there (and then on conda-forge) is planned; these commands will get shorter then.

Pick the extras you need:

| Extra | Adds | For |
|---|---|---|
| `lan` | pyvisa, pyvisa-py | Talking to a Proteus over the network |
| `dll` | pythonnet | Talking through Tabor's `TEPAdmin.dll` (Windows, PXIe) |
| `dev` | pytest, ruff | Running the tests and the linter |
| `docs` | mkdocs-material, mkdocstrings | Building this documentation |

Check a cloned install. No hardware is needed:

```bat
cd proteus-driver
pytest
```

## First steps on the simulator

The simulator behaves like a four-channel P2584M with a loopback cable from each TX channel
to the RX input of the same number, including the IQ path.

```python
from proteus_driver import Proteus, afg
from proteus_driver.digitizer import Digitizer, ScopeSettings, spectrum_dbfs

with Proteus.connect("sim") as p:
    print(p.idn)

    # TX: 100 MHz sine on channel 1, straight to the DAC at 2.5 GS/s
    plan = afg.plan_for(100e6, 2.5e9)
    afg.play(p, 1, "sine", 2.5e9, plan.length, plan.cycles)

    # RX: capture it on input 1 and find the peak
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, sample_rate=5.4e9, length=19200))
    codes = dig.acquire()
    f, db = spectrum_dbfs(codes, dig.actual_rate)
    print(f"peak at {f[db.argmax()] / 1e6:.1f} MHz")
```

And a modulated signal through the IQ path:

```python
from proteus_driver import Proteus
from proteus_driver.modulation import generate
from proteus_driver.rf import VSG, IQReceiver, record_length_for_symbols
from proteus_driver.vsa import analyze

w = generate("16QAM", symbol_rate=20e6, iq_rate=1.125e9)

with Proteus.connect("sim") as p:
    VSG(p).play(w, channel=1, cf=2.2e9, interpolation=8)          # DAC clock 9 GS/s

    rx = IQReceiver(p)
    rx.configure(channel=1, cf=2.2e9, adc_rate=2.25e9,
                 length=record_length_for_symbols(20e6, 2.25e9))
    r = analyze(rx.acquire_iq(), rx.iq_rate, "16QAM", 20e6, ref_symbols=w.symbols)
    print(r.metrics["EVM rms (%)"], r.metrics["MER (dB)"])
```

## On a real instrument

Change the connect line. Everything else stays the same.

```python
Proteus.connect("lan", host="192.168.1.50")     # LAN, SCPI port 5025
Proteus.connect("dll")                          # PXIe through TEPAdmin.dll, first unit found
Proteus.connect("dll", slot_id=3)               # ...or a given slot
```

For LAN, the PC and the instrument must be on the same subnet. If you don't know the
address, see [finding units on the network](connecting.md#finding-units-on-the-network).

Use an attenuator on any loopback cable between TX and RX.
