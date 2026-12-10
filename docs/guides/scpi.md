# SCPI commands

The playback and capture functions send the commands for you. For anything else there are
three levels.

## Raw SCPI

```python
from proteus_driver import Proteus

with Proteus.connect("sim") as p:
    p.write(":INST:CHAN 1")
    p.write(":VOLT 0.4")
    print(p.query(":VOLT?"))
    p.check_errors()                  # raises if the error queue isn't empty
```

## Command keys

Every SCPI command Wave Design Studio sends has a symbolic key: 989 of them in 28
subsystems. `p.run(key, *values)` builds the command from the key and sends it, so the
mapping lives in one place.

```python
from proteus_driver import CMD, Proteus

print(CMD.search("NCO"))                       # keys whose name or SCPI mentions NCO
print(CMD.build("TRIGGER_LEVEL", 0.3))         # the SCPI string, without sending it

with Proteus.connect("sim") as p:
    p.run("TRIGGER_LEVEL", 0.3)
```

The full table, with each key's SCPI, kind (query, set or action) and area, is in
[scpi_map.csv](https://github.com/Tabor-Electronics/proteus-driver/blob/main/docs/scpi_map.csv).

## The generated API

The same keys as methods, grouped by subsystem, so an editor can autocomplete them:

```python
from proteus_driver import Proteus

with Proteus.connect("sim") as p:
    p.cmd.trigger.set_level(0.3)
```

It is generated from the command table by `tools/gen_api.py`; don't edit `generated.py` by
hand.

!!! note
    Some keys in the table come from older Tabor instruments and aren't Proteus commands,
    and a few spellings differ from what the firmware accepts (for example `:INST:SEL` vs
    `:INST:CHAN`). The playback and capture functions use the spellings confirmed on
    hardware. See [hardware and WDS notes](../wds-notes.md).
