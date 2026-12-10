# CLAUDE.md — guidance for AI coding assistants on proteus-driver

Python driver for the Tabor Proteus AWG/AWT, shared by Proteus Studio (GUI), gr-proteus
(GNU Radio) and scripts. Instrument I/O goes through the unchanged `TEPAdmin.dll`, over LAN,
or through the simulator.

## Layout (`src/proteus_driver/`)
- `transport/`: `dll` (TEPAdmin via pythonnet), `lan` (PyVISA socket), `sim` (simulator), `discovery` (LAN scan). Only this layer talks to hardware.
- `commands/wds_commands.json`: the 989 WDS command keys mapped to SCPI. `generated.py` is AUTO-GENERATED from it (`python tools/gen_api.py`); never edit it by hand.
- `instrument.py`: `Proteus` (connection, lock, write/query/run) and `Channel`.
- `afg.py`, `waveplan.py`: direct-mode playback. `play_samples()` is the one proven direct sequence; `play()` builds standard waveforms on top of it.
- `rf.py`: IQ paths. `VSG` (DUC playback), `IQReceiver` (DDC capture), rate rules, `CHANNEL_MODE`.
- `digitizer.py`: real-sample capture.
- `modulation.py`, `pulse.py`, `analog.py`, `signals.py`, `impairments.py`, `vsa.py`: pure-NumPy signal building and analysis (no instrument needed).
- `standard_waves.py`: waveform maths ported bit-exact from WDS; oracles in `tests/reference/`.

No GUI or application state belongs here: what an app last played, listeners, Qt objects.
Those live in the application (Proteus Studio's `tx_state.py`).

## Workflow
1. Implement in the right module; hold `inst.lock` for multi-command sequences; check each command with `:SYST:ERR?` (`afg._check`).
2. Make it work on the simulator (extend `transport/simulated.py` if needed).
3. Test the exact SCPI sequence (`p.t.history`) and a loopback result where it makes sense.
4. Docstring with a runnable example; guide section in `docs/` if users need it; hardware facts in `docs/hardware-rules.md` and `docs/wds-notes.md` marked confirmed or to confirm.
5. `ruff check . && pytest && mkdocs build --strict` must pass. Note API changes in `docs/changelog.md`.

## Rules
- Never commit WDS source code, binaries, or references to WDS internals (class, method or file names). Describe behaviour in terms of SCPI.
- Never modify or redistribute `TEPAdmin.dll`.
- Everything must run with `Proteus.connect("sim")`. Tests never need hardware or network.
- Prefer SCPI spellings confirmed on hardware over the command table where they differ (e.g. `:INST:CHAN`, not `:INST:SEL`).
