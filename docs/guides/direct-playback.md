# Direct playback

In direct mode every sample you write goes straight to the DAC at the sample clock: no IQ,
no interpolation, no NCO. A 1 GHz sine is built as 1 GHz samples at, say, 9 GS/s.

## A standard waveform at a frequency

A looping segment of *L* samples holding *c* whole cycles plays at *f = c · fs / L*.
`afg.plan_for()` searches the allowed lengths (multiples of 64, from 1024 samples) for the
one that gets closest to the frequency you want, using whole cycles so the loop joins
without a glitch. It reports the frequency that will actually play.

```python
from proteus_driver import Proteus, afg

plan = afg.plan_for(1.5e9, 9e9)
print(plan.length, plan.cycles, plan.frequency, plan.ppm)

with Proteus.connect("sim") as p:
    info = afg.play(p, 1, "sine", 9e9, plan.length, plan.cycles)
    print(info["freq"], info["dac_bits"])
```

Shapes: `sine`, `triangle`, `square`, `ramp`, `sinc`, `gaussian`, `exponential`, `noise`.
Shape options go in `params`, for example a 25 % duty square:

```python
from proteus_driver import Proteus, afg

with Proteus.connect("sim") as p:
    afg.play(p, 2, "square", 2.5e9, 4096, cycles=4, params={"duty": 25})
```

The waveforms match Wave Design Studio's sample for sample.

## Your own samples

`afg.play_samples()` plays any waveform: floats from −1 to +1 (values outside are clipped),
or ready-made unsigned DAC codes.

```python
import numpy as np

from proteus_driver import Proteus, afg

fs = 9e9
t = np.arange(65536) / fs
chirp = np.sin(2 * np.pi * (500e6 * t + 0.5 * 1e9 / t[-1] * t**2))    # 0.5 to 1.5 GHz sweep

with Proteus.connect("sim") as p:
    afg.play_samples(p, 1, chirp, fs)
```

For a clean loop, make the segment a whole number of periods of your signal, and a multiple
of 64 samples.

## Impairments

`afg.play()` can add noise or a spur before download:

```python
from proteus_driver import Proteus, afg

with Proteus.connect("sim") as p:
    info = afg.play(p, 1, "sine", 2.5e9, 1600, 64,
                    impairments={"snr_db": 30, "spur_freq_hz": 150e6, "spur_dbc": -40})
    print(info["impairments_applied"])
```

The waveform is rescaled so its peak stays within full scale; `impairments_applied` reports
what was actually added.

## What the driver does for you

The command sequence (`*CLS`, `:INST:CHAN`, `:SOUR:MODE DIR`, `:SOUR:INT NONE`,
`:FREQ:RAST`, `:TRAC:DEF`, `:TRAC:SEL`, `:TRAC:DATA`, `:FUNC:MODE:SEGM`, `:OUTP ON`) is the
one proven on a P9484M. Two details matter:

- **Interpolation is switched off.** `:SOUR:MODE DIR` alone leaves an earlier X8 from IQ
  playback in place, and the samples then play at fs/8.
- **Sample size follows the model**, read once from `*IDN?`: 16-bit on most Proteus models
  (the P9484M included, at every rate), 8-bit on the P908x. See
  [hardware rules](../hardware-rules.md).

Sample rates from 0.1 to 9 GS/s are accepted; above 2.5 GS/s the other channel of the same
DAC chip is unavailable (see [channel pairs](../hardware-rules.md#dac-channel-pairs)).
