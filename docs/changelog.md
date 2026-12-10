# Changelog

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
