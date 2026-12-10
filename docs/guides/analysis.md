# Analysing signals

The analysis functions are plain NumPy: they work on any captured IQ, from a Proteus or
anywhere else.

## Digital modulation: EVM and friends

```python
from proteus_driver import Proteus
from proteus_driver.modulation import generate
from proteus_driver.rf import VSG, IQReceiver, record_length_for_symbols
from proteus_driver.vsa import analyze

w = generate("16QAM", symbol_rate=20e6, iq_rate=1.125e9)

with Proteus.connect("sim") as p:
    VSG(p).play(w, channel=1, cf=2.2e9)
    rx = IQReceiver(p)
    rx.configure(channel=1, cf=2.2e9, length=record_length_for_symbols(20e6, 2.25e9))
    r = analyze(rx.acquire_iq(), rx.iq_rate, "16QAM", symbol_rate=20e6,
                filter="RRC", alpha=0.35, ref_symbols=w.symbols)

for name, value in r.metrics.items():
    print(name, value)
```

`analyze()` recovers timing, carrier frequency and phase, then measures:

| Metric | Meaning |
|---|---|
| EVM rms / peak (%) | Error vector against the ideal constellation point |
| MER (dB) | Modulation error ratio (signal power over error power) |
| Mag error / Phase error rms | The error split into amplitude and phase |
| Frequency error (Hz) | Carrier offset between TX and RX |
| IQ offset (dB) | Carrier leakage |
| IQ gain imbalance (dB), Quadrature error (deg) | IQ imbalance, measured in the signal's frame |
| Symbols analysed, Symbol timing | How much was measured, and where the symbol centres fell |
| IQ sign from | How I/Q orientation was settled: from `ref_symbols` if given |

A square constellation looks the same rotated by 90°, so on its own the analysis can't tell
which way round I and Q are. Pass `ref_symbols` (the transmitted pattern, `w.symbols`) and
it resolves that by correlation.

`r.symbols`, `r.ideal` and `r.error` hold the per-symbol data for plots.

## Analog signals

```python
from proteus_driver.analog import analyze_analog, generate_analog

w = generate_analog("FM", iq_rate=140.625e6, mod_freq=1e6, fm_deviation=5e6)
r = analyze_analog(w.iq, w.iq_rate, "FM")
print(r.metrics)
```

Kinds: `Tone`, `Two-tone` (with IMD3), `AM` (depth and rate), `FM` (deviation and rate),
`PM` (deviation and rate).

## Pulses

```python
import numpy as np

from proteus_driver.pulse import analyze_pulse, generate_pulse

w = generate_pulse(iq_rate=140.625e6, width=2e-6, pri=20e-6, chirp_bw=20e6)
r = analyze_pulse(np.tile(w.iq, 3), w.iq_rate)          # three PRIs, as a capture would hold
print(r.metrics["Pulse width (s)"], r.metrics["PRI (s)"], r.metrics["Chirp bandwidth (Hz)"])
```

Measures pulse width, PRI, PRF and duty cycle (these need at least two pulses in the
capture), rise and fall time, overshoot, droop, on/off ratio, and the chirp's bandwidth
and rate.

## Spectra

`vsa.spectrum(iq, iq_rate, center)` gives a windowed spectrum of complex IQ in dB, with
frequencies centred on `center`. `digitizer.spectrum_dbfs(x, rate)` does the same for real
samples in dBFS.
