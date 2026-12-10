# The Proteus instrument

Tabor's **Proteus** is a family of arbitrary waveform generators. The **AWT** (arbitrary
waveform transceiver) models also have a digitizer, so one box both **transmits** (TX) and
**receives** (RX). This driver names everything that way: TX for the DAC outputs, RX for
the ADC inputs.

Models differ in channel count, DAC rate and sample size. What is written here is what the
driver uses and what has been confirmed on a **P9484M**; check your model's datasheet for
its exact limits, and see [hardware rules](hardware-rules.md) for what is confirmed.

```mermaid
flowchart LR
    subgraph TX["TX: each DAC channel"]
        MEM["Waveform memory<br/>(segments)"] --> MODE{"Mode"}
        MODE -->|Direct| DAC["DAC<br/>up to 9 GS/s"]
        MODE -->|DUC| INT["Interpolation<br/>X2 / X4 / X8"] --> NCO["NCO mixer<br/>→ centre frequency"] --> DAC
        DAC --> OUT(("TX out"))
    end
    subgraph RX["RX: digitizer"]
        IN(("RX in")) --> ADC["ADC, 12-bit<br/>up to 5.4 GS/s"]
        ADC --> RMODE{"DDC"}
        RMODE -->|Off: real samples| RAW["Real samples<br/>Digitizer"]
        RMODE -->|Complex| DDC["NCO mixer + decimate ÷16<br/>IQReceiver"]
    end
```

## The DACs (TX)

Each TX channel plays waveforms from its own memory. A waveform is a **segment**: a block
of samples that loops for as long as the output is on.

### Direct mode

The DAC plays the segment's samples exactly as they were written. In the driver:
`afg.play()` and `afg.play_samples()` ([guide](guides/direct-playback.md)).

- **Sample rate:** up to 9 GS/s on the P948x models (2.5 GS/s on the P258x).
- **Sample size depends on the model:** the P908x models take 8-bit samples. The others,
  the P9484M included, take 16-bit samples, written as unsigned codes with mid-scale at 0 V.
- **Frequency:** a segment of *L* samples holding *c* whole cycles plays at *c · fs / L*. So the
  frequency is set by the segment length and the sample clock, and changing the clock moves
  it.
- **Interpolation must be off.** Switching to direct mode does not turn off interpolation left
  on by the DUC mode. A segment would then play at a fraction of the clock. The driver sends
  `:SOUR:INT NONE` for you.

### Channel pairs

The DACs are dual-channel chips (TI DAC38RF83): channels 1 and 2 share one, as do 3 and 4.
Above a 2.5 GS/s DAC clock a chip drives only one channel, so the other channel of the pair
is unavailable. See [hardware rules](hardware-rules.md#dac-channel-pairs) for what else is
still to be confirmed about pairs.

### DUC (IQ) mode

The segment holds **complex baseband**, I and Q interleaved as one stream (IQ mode
**ONE**). The **digital up-converter** interpolates it by 2, 4 or 8, and an **NCO**
(numerically controlled oscillator) shifts it to the centre frequency. In the driver:
`rf.VSG` ([guide](guides/iq-playback.md)).

- **IQ sample rate:** at most **2.5 GS/s**, written in 16-bit mode.
- **DAC clock:** IQ rate × interpolation, up to 9 GS/s. For example 1.125 GS/s × 8 = 9 GS/s.
- **Bandwidth:** the IQ rate sets how wide the signal can be. At 1.125 GS/s the baseband must
  stay within about ±500 MHz of the centre.
- **Frequency:** the NCO sets the centre frequency, so the waveform itself only has to
  describe the modulation.
- **+6 dB NCO gain:** an option that raises the NCO output by 6 dB.

### Images and Nyquist

A DAC running at *fs* produces images around multiples of *fs*. A 1 GHz tone at 9 GS/s
also appears at 8 GHz and 10 GHz. Anything sampled by the RX side folds back into its own
Nyquist band, which is why that 8 GHz image shows up near 2.6 GHz on a 5.4 GS/s scope.

## The ADC (RX)

The digitizer samples the RX inputs with a **12-bit ADC**: codes 0 to 4095, with 2048 at
mid-scale. Input range is **HIGH**, **MED** or **LOW**.

### Real (direct) sampling

The ADC samples are returned as they are. In the driver: `digitizer.Digitizer`
([guide](guides/capture.md)).

- **Single-channel mode:** up to **5.4 GS/s**, so signals up to 2.7 GS/s (Nyquist) are seen directly.
- **Readback:** the digitizer reports the rate it actually runs at (`Digitizer.actual_rate`). Use
  that one, not the rate you asked for.

### DDC (complex) mode

A **digital down-converter** mixes the input with its own NCO at the centre frequency
and decimates it, returning I and Q. In the driver: `rf.IQReceiver`.

- **ADC clock:** 2.25 GS/s (dual-channel mode).
- **Decimation:** ÷16, giving an IQ rate of **140.6 MS/s**. Signals up to about 125 MHz wide can be
  analysed.
- **Data:** I and Q come back interleaved as offset-binary words, mid-scale 16384.
- **Clock source:** the DDC is clocked from the AWG, so TX and RX stay locked together.

## Direct and IQ, side by side

| | TX | RX |
|---|---|---|
| **Direct** | `afg.play`, `afg.play_samples`: samples straight to the DAC | `Digitizer`: real ADC samples |
| **IQ** | `rf.VSG`: complex baseband through the DUC | `rf.IQReceiver`: complex baseband from the DDC |

The two RX modes share the one digitizer, so only one runs at a time. A TX channel is in
one mode at a time; `rf.CHANNEL_MODE` records the last mode the driver put each channel in.

## Talking to the instrument

| Transport | How |
|---|---|
| **LAN** | SCPI over a TCP socket, port 5025. Every setting command is followed by `*OPC?` so errors surface at once. |
| **DLL** | Tabor's driver DLL, for instruments in a PXIe chassis |
| **Simulation** | No hardware. TX channel N is looped back to RX channel N, including the DUC → DDC path |

Errors are read from the instrument's queue with `:SYST:ERR?`. The playback functions clear
the queue before a download and check after each command, so a refusal names the command
that caused it. See [connecting](connecting.md) and [troubleshooting](troubleshooting.md).
