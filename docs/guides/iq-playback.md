# IQ playback

In IQ (DUC) mode a channel plays **complex baseband**. The digital up-converter
interpolates it by 2, 4 or 8 and an NCO shifts it to the centre frequency, so the waveform
only has to describe the modulation.

- **IQ rate** up to 2.5 GS/s.
- **DAC clock** = IQ rate × interpolation, up to 9 GS/s. For example 1.125 GS/s × X8 = 9 GS/s.
- **Bandwidth:** the signal must fit inside the IQ rate (about ±500 MHz at 1.125 GS/s).

## A modulated signal

```python
from proteus_driver import Proteus
from proteus_driver.modulation import generate
from proteus_driver.rf import VSG

w = generate("64QAM", symbol_rate=50e6, iq_rate=1.125e9, filter="RRC", alpha=0.25)

with Proteus.connect("sim") as p:
    VSG(p).play(w, channel=1, cf=3.5e9, interpolation=8)
```

Modulations: QPSK, 8QAM, 16QAM, 32QAM, 64QAM, 128QAM. Filters: RRC, RC, Gaussian, None.
The waveform is built to loop seamlessly: the symbol count is rounded up to a whole,
legal length.

## Every signal type through one call

`signals.build_signal()` builds any of the signal types by name: `Tone`, `Two-tone`, `AM`,
`FM`, `PM`, the QAM presets and `Pulse`.

```python
from proteus_driver import Proteus
from proteus_driver.rf import VSG
from proteus_driver.signals import build_signal

am = build_signal("AM", iq_rate=1.125e9, mod_freq=5e6, am_depth=60)
radar = build_signal("Pulse", iq_rate=1.125e9, pulse_width=1e-6, pri=10e-6, chirp_bw=50e6)

with Proteus.connect("sim") as p:
    VSG(p).play(am, channel=1, cf=2e9)
    VSG(p).play(radar, channel=3, cf=9e9 / 2)
```

## Your own IQ

Wrap any complex array in an `IQWaveform`. Full scale is |I| and |Q| = 1; the length should
be a multiple of 32 IQ samples.

```python
import numpy as np

from proteus_driver import Proteus
from proteus_driver.modulation import IQWaveform
from proteus_driver.rf import VSG

iq_rate = 1.125e9
n = 4096
iq = 0.8 * np.exp(2j * np.pi * 64 * np.arange(n) / n)        # tone 64 * 1.125e9 / 4096 = 17.6 MHz
w = IQWaveform(iq=iq, symbols=np.empty(0), modulation="custom", symbol_rate=iq_rate,
               iq_rate=iq_rate, filter="none", alpha=0.0)

with Proteus.connect("sim") as p:
    VSG(p).play(w, channel=1, cf=1e9, interpolation=8)
```

## Several segments and pulse trains

`VSG.play()` handles one segment. To play several, for example an "on" and an "off" segment
for a pulse train, upload each with `rf.upload_iq()`, switch the DUC on once with
`rf.set_duc()`, and sequence them with a task table:

```python
import numpy as np

from proteus_driver import Proteus
from proteus_driver.rf import set_duc, upload_iq
from proteus_driver.tasks import Task, write_task_table

with Proteus.connect("sim") as p:
    upload_iq(p, 1, np.full(2048, 1 + 1j), segment=1)      # on: 1.86 us at 1.1 GS/s
    upload_iq(p, 1, np.zeros(1024), segment=2)             # off: 0.93 us
    set_duc(p, 1, iq_rate=1.1e9, interpolation=8, cf=2.422e9)
    write_task_table(p, 1, [Task(1, digitizer_trigger=True), Task(2, loops=10)])
    p.write(":OUTP ON")
```

Upload all the segments **before** `set_duc()`: each upload sets the DAC to 2.5 GS/s while
it writes. `digitizer_trigger=True` lets a capture start exactly at that task (see
[capturing](capture.md#timing-between-captures)).

## Impairments

Add noise and IQ errors to a waveform before you play it, to test a receiver or check a
measurement:

```python
from proteus_driver.impairments import Impairments, impair_waveform
from proteus_driver.modulation import generate

w = generate("16QAM", symbol_rate=20e6, iq_rate=1.125e9)
bad = impair_waveform(w, Impairments(snr_db=25, gain_imbalance_db=0.5, quadrature_error_deg=2))
print(bad.extra["impairments"])
```

| Impairment | Field |
|---|---|
| Noise, band-limited to the signal (so MER ≈ SNR) | `snr_db` |
| Gain imbalance | `gain_imbalance_db` |
| Quadrature error | `quadrature_error_deg` |
| Carrier leakage (IQ offset) | `iq_offset_dbc` |
| Frequency offset (snapped to loop seamlessly) | `freq_offset_hz` |
| Phase noise | `phase_noise_deg_rms` |

## Rules the driver checks

`rf.check_iq_rates()` runs before every upload and refuses an IQ rate above 2.5 GS/s or a DAC
clock above 9 GS/s, with a hint (for example "use X4 or more"). The sequence it sends is the
DUC sequence proven on a P9484M: the segment is written with the DAC at 2.5 GS/s, then
`:SOUR:MODE DUC`, `:SOUR:INT`, `:SOUR:IQM ONE`, the DAC clock and `:SOUR:NCO:CFR1`. Each
command is checked with `:SYST:ERR?`.
