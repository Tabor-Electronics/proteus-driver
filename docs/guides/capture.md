# Capturing

The AWT models have a digitizer with a **12-bit ADC** and two inputs. It runs in one of two
modes at a time.

| | Real (direct) | IQ (DDC) |
|---|---|---|
| Class | `digitizer.Digitizer` | `rf.IQReceiver` |
| Returns | ADC codes, 0 to 4095 (mid-scale 2048) | complex samples, about ±1 |
| Rate | up to 5.4 GS/s (single channel) | ADC rate ÷ 16; 2.25 GS/s gives 140.625 MS/s |
| Bandwidth | up to 2.7 GHz (Nyquist) | about 125 MHz around the centre frequency |

Both work the same way: **configure once, then capture as often as you like.** Each capture
is gap-free inside, with a gap between captures while the data is read.

## Real samples

```python
from proteus_driver import Proteus
from proteus_driver.digitizer import ADC_MID, Digitizer, ScopeSettings, find_trigger

with Proteus.connect("sim") as p:
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, sample_rate=5.4e9, length=19200, range="HIGH"))
    codes = dig.acquire()                         # numpy uint16
    volts_ish = (codes.astype(float) - ADC_MID) / ADC_MID
    i = find_trigger(volts_ish, level=0.0, slope="rising")
    print(dig.actual_rate, codes.size, i)
```

- **Use `dig.actual_rate`**, the rate the digitizer reports it is running at, not the one
  you asked for.
- **Length** is in samples. Input **range** is `HIGH`, `MED` or `LOW`.
- By default triggering is done in software (`find_trigger`) on a free-running capture. To
  start captures from the TX instead, see [timing between captures](#timing-between-captures).

## IQ through the DDC

```python
from proteus_driver import Proteus
from proteus_driver.rf import IQReceiver, record_length_for_symbols

with Proteus.connect("sim") as p:
    rx = IQReceiver(p)
    rx.configure(channel=1, cf=2.2e9, adc_rate=2.25e9,
                 length=record_length_for_symbols(symbol_rate=20e6, adc_rate=2.25e9))
    iq = rx.acquire_iq()
    print(iq.size, rx.iq_rate)
```

- **Length** counts I and Q words, so a length of *N* returns *N*/2 complex samples. It is
  rounded down to a multiple of 96. `record_length_for_symbols()` and `record_length_for()`
  (for pulses) pick a length that holds enough of your signal.
- **Decimation** is read from the instrument (`:DIG:DDC:DEC?`); 16 is assumed if it can't be.
- The DDC is clocked from the AWG, so TX and RX stay locked together.

## Timing between captures

By default captures are free-running (`trigger="CPU"`): a capture can start anywhere in a
looping TX waveform. To measure an absolute delay (a cable, a radar echo), give the capture a
fixed time reference: play the TX from a [task table](iq-playback.md#several-segments-and-pulse-trains)
with `digitizer_trigger=True` on the task that should start the capture, and set the
digitizer to trigger from it:

```python
from proteus_driver import Proteus
from proteus_driver.digitizer import Digitizer, ScopeSettings

with Proteus.connect("sim") as p:
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, sample_rate=5.4e9, length=19200, trigger="TASK1"))
    dig.set_trigger("CPU")          # back to free-running, without reconfiguring
```

The trigger is generated inside the instrument, so there is no cable and no jitter from the
PC. Whether the capture sequence's `:DIG:TRIG:IMM` overrides a TASK trigger is still to be
confirmed on hardware (see [hardware rules](../hardware-rules.md)).
