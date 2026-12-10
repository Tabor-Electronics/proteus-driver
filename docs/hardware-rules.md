# Hardware rules

The limits the driver works to. Each is marked:

- **Confirmed**: seen on a real instrument (a P9484M, firmware 1.240.36, over LAN, unless
  noted).
- **Datasheet**: from Tabor's documentation, not yet checked on hardware by this project.
- **To confirm**: what the driver assumes today; it needs checking on hardware or in the
  manual.

Where the driver enforces a rule, the last column says how.

## TX: direct mode

| Rule | Value | Status | Enforced |
|---|---|---|---|
| Sample clock | 0.1 to 9 GS/s (P948x); 2.5 GS/s on the P258x | Confirmed at 9 GS/s; P258x datasheet | `afg.check_rate()` raises |
| Sample size, P9484M and other non-P908x models | 16-bit at every rate | Confirmed (9 GS/s) | chosen from `*IDN?` |
| Sample size, P908x | 8-bit, unsigned, mid-scale 128 | To confirm | chosen from `*IDN?` |
| `:SYST:INF:DAC?` | answered M0 and later M1 on the same unit | Confirmed: unreliable, not used for known models | queried only for unknown models |
| Switching to direct mode | does **not** reset interpolation | Confirmed | `:SOUR:INT NONE` sent every time |
| Segment length | multiple of 64 samples, 1024 or more for planned waveforms | To confirm minimum | `waveplan` |

## TX: IQ (DUC) mode

| Rule | Value | Status | Enforced |
|---|---|---|---|
| IQ rate | ≤ 2.5 GS/s, uploaded in 16-bit mode | Confirmed | `rf.check_iq_rates()` raises |
| DAC clock | IQ rate × X2/X4/X8, ≤ 9 GS/s | Confirmed at 9 GS/s (X8) | `rf.check_iq_rates()` raises |
| IQ format | I and Q interleaved, one stream (`:SOUR:IQM ONE`), 16-bit | Confirmed | `IQWaveform.interleaved_codes()` |
| IQ segment length | multiple of 32 IQ pairs | Confirmed in use | `modulation.symbol_count_for_loop()` |
| P908x IQ mode | whether it exists, and its sample size | To confirm | — |

## DAC channel pairs

The DACs are dual-channel chips (TI DAC38RF83): channels 1 and 2 share one, as do 3 and 4.

| Rule | Status | Enforced |
|---|---|---|
| Above a 2.5 GS/s DAC clock (direct, or IQ after interpolation), a chip drives one channel only; its partner channel is unavailable | Confirmed (Tabor) | gr-proteus refuses; driver: to add |
| Which channel of the pair survives above 2.5 GS/s (assumed the odd one: 1 and 3) | To confirm | — |
| Whether both channels of a pair must run at the same DAC clock | To confirm (datasheet) | gr-proteus warns |
| Whether one channel can be direct while its partner is IQ | To confirm (datasheet) | gr-proteus warns |
| Whether interpolation is set per channel or per chip | To confirm (datasheet) | — |

## RX: digitizer

| Rule | Value | Status | Enforced |
|---|---|---|---|
| ADC | 12-bit, codes 0 to 4095, mid-scale 2048 | Confirmed | `digitizer.ADC_MID` |
| Real sampling rate | up to 5.4 GS/s, single-channel mode | Confirmed | read back as `actual_rate` |
| DDC ADC clock | 2.25 GS/s, dual-channel mode | Confirmed | `IQReceiver` default |
| DDC decimation | ÷16, so 140.625 MS/s at 2.25 GS/s | Confirmed at 2.25 GS/s | read with `:DIG:DDC:DEC?` |
| DDC data | I,Q interleaved, offset-binary, mid-scale 16384; 32- or 16-bit words | Confirmed in use; word size auto-detected | `rf.decode_ddc()` |
| RX channel 2 through the DDC | `:DIG:DDC:CFR2` / `:DIG:DDC:PHAS2` | To confirm | — |
| Frame length | multiple of 96 words | Confirmed in use | rounded down in `IQReceiver.configure()` |
| One digitizer mode at a time | real or DDC | Confirmed | gr-proteus refuses mixing |
| Trigger from a task (`:TASK:COMP:DTR ON`, `:DIG:TRIG:SOUR TASK1`) | used in Tabor's AWT pulse-modulation example | In use; exact timing to confirm | `ScopeSettings.trigger`, `tasks.Task(digitizer_trigger=True)` |
| `:DIG:TRIG:IMM` in the capture sequence with a TASK trigger: ignored, or forces a capture? | the example sends it for both trigger sources | To confirm | sent for every source today |

## Commands

| Rule | Status |
|---|---|
| Select a channel with `:INST:CHAN n`; the older table's `:INST:SEL` gives error 208 | Confirmed |
| Digitizer: `:DIG:CHAN:SEL 1`, `:DIG:ACQuire:FRAM:DEF n,len` work (the table's `:DIG:CHAN CH1`, `:DIG:ACQ:DEF` untested) | Confirmed / to confirm |

Found something on hardware? Record it here and in [hardware and WDS notes](wds-notes.md),
with the model and firmware.
