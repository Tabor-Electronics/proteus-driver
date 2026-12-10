# Changelog

## 0.1.2

- New `tasks` module: `Task` and `write_task_table()` play segments in a sequence with loops,
  and can fire the digitizer's TASK trigger, for pulse trains and TX-locked captures.
- New `rf.upload_iq()` and `rf.set_duc()`: load several IQ segments, then switch the DUC on
  once. `VSG.play()` now uses them and sends exactly the same commands as before.
- Digitizer: `ScopeSettings.trigger` (CPU, TASK1..4, EXT, CH1, CH2), and `set_trigger()` /
  `set_range()` to change them between captures. `IQReceiver.configure(trigger=...)` too.
- Simulator: `Proteus.connect("sim", loopback={1: 3})` cables TX 3 to RX 1 (default TX N to
  RX N for inputs 1 and 2). Plays task tables, honours the TASK trigger (captures start at the triggering
  task), and gives real (non-DDC) captures of a channel in IQ mode as I·cos − Q·sin at the NCO.

## 0.1.1

- Simulator: queries with an argument, such as `:INST:CHAN? MAX` (channel count), are
  answered instead of raising. Needed by the Proteus MCP server.

## 0.1.0

First release as a separate package. The code comes from Proteus Studio 0.1 (the
`proteus_studio` instrument modules), now shared by Proteus Studio, gr-proteus and other
tools.

- Import name `proteus_driver`. Proteus Studio 0.2 keeps the old `proteus_studio.<module>`
  paths working for one release.
- New: `afg.play_samples()` plays any waveform in direct mode, with the same proven command
  sequence `afg.play()` uses.
- Application state that lived in `rf` (what the GUI last played, and its listeners) moved to
  Proteus Studio. `rf.CHANNEL_MODE` stays.
- Documentation site, with guides, hardware rules, troubleshooting and an API reference.
  Docstring examples and simulator examples in the docs run as tests.
