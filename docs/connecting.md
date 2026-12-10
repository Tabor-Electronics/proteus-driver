# Connecting

## Opening a connection

`Proteus.connect(kind, **options)` opens a connection. Use it as a context manager so the
connection is closed when you're done, even after an error.

| Kind | Options | Needs | For |
|---|---|---|---|
| `"sim"` | `loopback={rx: tx}` (default `{1: 1, 2: 2}`) | nothing | Development and tests; no instrument. TX channels are looped back to RX inputs. |
| `"lan"` | `host`, `port=5025`, `timeout_ms=10000` | the `lan` extra | Benchtop units on the network |
| `"dll"` | `slot_id=None` (first found) | the `dll` extra and Tabor's Proteus driver | PXIe chassis through `TEPAdmin.dll` |

```python
from proteus_driver import Proteus

with Proteus.connect("sim") as p:
    print(p.idn)               # *IDN? reply
    print(p.options)           # installed options
    print(p.temperature)       # board temperature, deg C
```

The `"dll"` path uses `TEPAdmin.dll` from Tabor's Proteus driver installer
(`te_proteus_driver_*.exe`). The driver loads it unchanged and never redistributes it.
Close Wave Design Studio before connecting through the DLL to the same instrument.

## Finding units on the network

`transport.discovery.scan()` looks for Proteus units on every network adapter. It probes
addresses from the ARP table, VISA's resource list and each adapter's subnet, and asks
`*IDN?` on port 5025.

<!-- no-test -->
```python
from proteus_driver.transport import discovery

for unit in discovery.scan(progress=lambda done, total: None):
    print(unit.label())        # model, serial and address
    print(unit.host)
```

A direct cable between PC and instrument gives both a link-local address (169.254.x.x). A
full sweep of that range can take up to a minute; pass `deep_link_local=False` to skip it.
You can always connect by typing the IP address.

## Sending commands from several threads

`p.lock` is a re-entrant lock. Every playback and capture function in the driver holds it
for its whole command sequence, so another thread can't slip a command into the middle of an
upload. Hold it yourself for your own multi-command sequences:

```python
from proteus_driver import Proteus

with Proteus.connect("sim") as p:
    with p.lock:
        p.write(":INST:CHAN 2")
        p.write(":OUTP ON")
```

## Errors

On LAN every setting command is sent with `;*OPC?` appended, so the instrument answers
each one and a failure surfaces immediately as `ScpiError`. The playback functions also
clear the error queue (`*CLS`) before they start, and read `:SYST:ERR?` after every
command. A refusal raises `afg.InstrumentError` naming the command, for example:

```
the instrument rejected :SOUR:INT NONE: -113,"Undefined header"
```

`p.check_errors()` reads the queue for your own commands. The
[troubleshooting](troubleshooting.md) page lists the errors seen on hardware and what they
meant.
