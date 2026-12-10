"""AFG plays directly (no IQ), 8-bit above 2.5 GS/s; IQ limited to 2.5 GS/s; AI updates the tabs."""
from types import SimpleNamespace as NS

import pytest


def _tool(id_, name, inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


class FakeClient:
    def __init__(self, turns):
        self.turns = iter(turns)
        self.messages = self

    def create(self, **kw):
        return NS(content=next(self.turns))

from proteus_driver import Proteus, afg, rf
from proteus_driver.modulation import generate
from proteus_driver.transport import simulated as sim


def _hist(p):
    return p.t._t.history if hasattr(p.t, "_t") else p.t.history


def test_rate_never_decides_the_sample_size():
    assert afg.dac_bits_for(2.5e9) == 16 and afg.dac_bits_for(9e9) == 16


def test_unanswered_dac_query_falls_back_to_model_and_is_retried(monkeypatch):
    monkeypatch.setitem(sim.RESPONSES, ":SYST:INF:DAC?", "")          # no usable answer
    with Proteus.connect("sim") as p:                                  # sim IDN: P2584M
        assert afg.dac_bits_for(9e9, p) == 16 and afg.dac_mode(p) is None
        monkeypatch.setitem(sim.RESPONSES, ":SYST:INF:DAC?", "M0")    # answers later: used
        assert afg.dac_mode(p) == "M0"
    monkeypatch.setitem(sim.RESPONSES, ":SYST:INF:DAC?", "")
    monkeypatch.setitem(sim.RESPONSES, "*IDN?", "Tabor Electronics,P9082M,1,1.0")
    with Proteus.connect("sim") as p:
        assert afg.dac_bits_for(1e9, p) == 8


def test_model_decides_the_sample_size(monkeypatch):
    monkeypatch.setitem(sim.RESPONSES, ":SYST:INF:DAC?", "M1")         # ignored for a known model
    for idn, bits in (("Tabor Electronics,P9484M,1,1.240", 16), ("Tabor Electronics,P9082M,1,1.0", 8)):
        monkeypatch.setitem(sim.RESPONSES, "*IDN?", idn)
        with Proteus.connect("sim") as p:
            assert afg.dac_bits_for(9e9, p) == bits


def test_unknown_model_asks_the_instrument(monkeypatch):
    monkeypatch.setitem(sim.RESPONSES, "*IDN?", "Someone,X1,1,1")
    monkeypatch.setitem(sim.RESPONSES, ":SYST:INF:DAC?", "M1")
    with Proteus.connect("sim") as p:
        assert afg.dac_bits_for(1e9, p) == 8


@pytest.mark.parametrize("fs,model,bits", [(2.5e9, "P9484M", 16), (9e9, "P9484M", 16), (9e9, "P9082M", 8)])
def test_afg_plays_direct_with_right_sample_size(monkeypatch, fs, model, bits):
    monkeypatch.setitem(sim.RESPONSES, "*IDN?", f"Tabor Electronics,{model},1,1.240")
    with Proteus.connect("sim") as p:
        info = afg.play(p, 1, "sine", fs, 1600, 64)
        h = _hist(p)
        assert info["dac_bits"] == bits
        assert h.index(":SOUR:MODE DIR") < h.index(":SOUR:INT NONE") < h.index(f":FREQ:RAST {fs:.12g}") \
            < h.index(":TRAC:DEF 1,1600")
        assert f"<{1600 * bits // 8} bytes>" in "".join(h)
        assert not any("NCO" in c or "DUC" in c for c in h)


def test_afg_rate_limit():
    with Proteus.connect("sim") as p, pytest.raises(ValueError):
        afg.play(p, 1, "sine", 10e9, 1600, 64)


def test_iq_rate_limits():
    rf.check_iq_rates(9e9 / 4, 4)                       # 2.25 GS/s IQ: fine
    with pytest.raises(ValueError, match="2.5 GS/s IQ limit"):
        rf.check_iq_rates(9e9 / 2, 2)                   # 4.5 GS/s IQ: refused
    w = generate("QPSK", 10e6, 4.5e9, 256)
    with Proteus.connect("sim") as p, pytest.raises(ValueError):
        rf.VSG(p).play(w, interpolation=2)


def test_busy_instrument_is_retried_once(monkeypatch):
    with Proteus.connect("sim") as p:
        replies = iter(["11, Resource temporarily unavailable"])
        real = p.query
        monkeypatch.setattr(p, "query", lambda c: next(replies, None) or real(c) if c == ":SYST:ERR?" else real(c))
        afg.play(p, 1, "sine", 2.5e9, 1600, 64)                      # first check busy, retry passes
        h = _hist(p)
        assert h.count(":INST:CHAN 1") == 2


def test_play_samples_is_the_direct_sequence_for_any_waveform():
    import numpy as np

    from proteus_driver.instrument import to_dac_codes

    x = 0.8 * np.sin(2 * np.pi * 37 * np.arange(4096) / 4096)
    p = Proteus.connect("sim")
    p.write(":SOUR:INT X8")                            # left over from IQ use
    n0 = len(p.t.history)
    info = afg.play_samples(p, 2, x, 2.5e9)
    sent = p.t.history[n0:]
    cmds = [c for c in sent if not c.startswith((":SYST:ERR", "*IDN"))]   # *IDN?: model lookup
    assert cmds[:5] == ["*CLS", ":INST:CHAN 2", ":SOUR:MODE DIR", ":SOUR:INT NONE", ":FREQ:RAST 2500000000"]
    assert cmds[-2:] == [":FUNC:MODE:SEGM 2", ":OUTP ON"]
    assert info == {"channel": 2, "fs": 2.5e9, "length": 4096, "dac_bits": 16, "segment": 2}
    assert p.t.segments[2] == to_dac_codes(x, 16).astype("<u2").tobytes()
    assert rf.CHANNEL_MODE[2] == "DIR"


def test_play_samples_checks_the_rate():
    import numpy as np

    with pytest.raises(ValueError):
        afg.play_samples(Proteus.connect("sim"), 1, np.zeros(1024), 10e9)
