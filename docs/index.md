# proteus-driver

A Python driver for the **Tabor Proteus** family of arbitrary waveform generators (AWG) and
transceivers (AWT). It handles the connection, the SCPI, playback, capture, and the signal
maths around them, so applications don't have to.

```python
from proteus_driver import Proteus, afg

with Proteus.connect("lan", host="192.168.1.50") as p:     # or "sim": no hardware needed
    plan = afg.plan_for(1e9, 9e9)                           # 1 GHz at a 9 GS/s DAC clock
    afg.play(p, 1, "sine", 9e9, plan.length, plan.cycles)   # straight to the DAC
```

## What it does

| | |
|---|---|
| **Connect** | LAN (SCPI socket), Tabor's `TEPAdmin.dll` (PXIe), or a built-in simulator that loops TX back to RX. Find units on the network. |
| **Direct playback** | Any waveform straight to the DAC at up to 9 GS/s; standard shapes set by frequency. |
| **IQ playback** | Complex baseband through the digital up-converter (interpolation and NCO) to a carrier. |
| **Capture** | Real samples from the 12-bit ADC (up to 5.4 GS/s), or complex IQ through the digital down-converter. |
| **Signals** | QPSK to 128QAM, pulses and chirps, tones, AM/FM/PM, with impairments such as noise and IQ imbalance. |
| **Analysis** | EVM, MER, frequency error, IQ offset and imbalance; pulse width, PRI, rise time; AM depth, FM deviation. |
| **Every command** | All 989 SCPI command keys as a table and as a generated, autocompleting API. |

Every function runs against the simulator, so you can develop and test without an
instrument.

## Who uses it

- [**Proteus Studio**](https://github.com/Tabor-Electronics/proteus-studio): the desktop GUI and AI assistant.
- [**gr-proteus**](https://github.com/Tabor-Electronics/gr-proteus): GNU Radio sink and source blocks.
- Your own scripts and test systems.

## Where to start

1. [Getting started](getting-started.md): install, then play and capture on the simulator.
2. [The Proteus instrument](instrument.md): DACs, ADC, and the direct and IQ modes.
3. The guides, starting with [direct playback](guides/direct-playback.md).
4. [Hardware rules](hardware-rules.md): the limits the driver enforces, and which are confirmed on hardware.

The [API reference](api/instrument.md) is generated from the code, and the examples in it
are run as tests.
