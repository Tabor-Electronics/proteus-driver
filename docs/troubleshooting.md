# Troubleshooting

The playback functions clear the error queue before they start and check `:SYST:ERR?` after
every command, so a failure raises `afg.InstrumentError` naming the command:
*"the instrument rejected :SOUR:INT NONE: …"*.

## Instrument errors

| Error | Seen when | What to do |
|---|---|---|
| **205, invalid data type**, or "unfinished operation" | Samples in the wrong size: 8-bit data sent to a 16-bit model | Fixed: the sample size is chosen by model. Report it with your `*IDN?` if it comes back. |
| **208, syntax error** | A command the firmware doesn't know. `:INST:SEL` from the older command table did this. | Fixed: channels are selected with `:INST:CHAN`. For your own commands, check the spelling in the manual. |
| **11, Resource temporarily unavailable** | Even `:INST:CHAN 1` refused. The instrument was stuck, probably after a capture was cut off mid-transfer. | Direct playback retries once. If `:SYST:ERR?` keeps returning it, close every application connected to the instrument (including WDS), power-cycle it and reconnect. |
| **VI_ERROR_TMO** (timeout) | The instrument didn't answer within the timeout (10 s on LAN), often a capture that never returned data | Retry the capture. If it repeats, check `:SYST:ERR?`, then power-cycle. Raise `timeout_ms` for very long captures. |

## Symptoms

**A direct-mode tone comes out as a comb of lines, at a fraction of the frequency.**
Interpolation was left on from IQ use (`:SOUR:INT?` reads X8), so the samples play at
fs/8. `afg.play()` and `afg.play_samples()` switch it off. If you write your own direct-mode
sequence, send `:SOUR:INT NONE`.

**A tone also shows up somewhere unexpected.** A DAC at fs makes images around multiples of
fs (1 GHz at 9 GS/s also appears at 8 and 10 GHz), and the ADC folds everything into its own
Nyquist band. An 8 GHz image shows up near 2.6 GHz on a 5.4 GS/s capture.

**The analysis says the signal is too wide.** The DDC delivers about 125 MHz of usable
bandwidth (140.625 MS/s). Lower the symbol rate, or capture in real mode instead.

**Too few symbols to analyse.** Make the record longer: `record_length_for_symbols()` picks a
length for a given number of symbols.

**The other channel stopped, or won't play.** Above a 2.5 GS/s DAC clock a DAC chip drives
only one of its two channels. See [channel pairs](hardware-rules.md#dac-channel-pairs).

**Nothing found on the LAN.** The PC and instrument must be on the same subnet. With a direct
cable both use 169.254.x.x addresses and the sweep can take up to a minute. You can always
connect by IP address.

**`ModuleNotFoundError: pyvisa` or `clr`.** Install the extra you need: `pip install -e
".[lan]"` for LAN, `".[dll]"` for the DLL.
