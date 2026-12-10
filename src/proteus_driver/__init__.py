"""proteus_driver — Python driver for the Tabor Proteus AWG / AWT.

    from proteus_driver import Proteus

    with Proteus.connect("sim") as p:          # or "lan", host="192.168.1.50"; or "dll"
        print(p.idn)

Shared by Proteus Studio (GUI), gr-proteus (GNU Radio blocks) and other tools.
"""
from .commands import CMD
from .instrument import Channel, Proteus

__version__ = "0.1.1"
__all__ = ["CMD", "Channel", "Proteus"]
