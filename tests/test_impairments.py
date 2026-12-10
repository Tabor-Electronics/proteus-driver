"""Impairments: each IQ one is read back by the VSA; AFG noise/spur; AI plumbing."""
from types import SimpleNamespace as NS

import numpy as np
import pytest

from proteus_driver import afg, vsa
from proteus_driver.impairments import Impairments, impair_waveform
from proteus_driver.modulation import generate

W = generate("16QAM", 10e6, 1.125e9, 1024, "RRC", 0.35)


def _measure(imp):
    wi = impair_waveform(W, Impairments.from_dict(imp))
    return vsa.analyze(np.tile(wi.iq, 2)[:200_000], W.iq_rate, "16QAM", 10e6, "RRC", 0.35).metrics, wi


@pytest.mark.parametrize("imp,key,want,tol", [
    ({"gain_imbalance_db": 1.0}, "IQ gain imbalance (dB)", 1.0, 0.05),
    ({"quadrature_error_deg": 3.0}, "Quadrature error (deg)", 3.0, 0.1),
    ({"iq_offset_dbc": -30}, "IQ offset (dB)", -30.0, 0.5),
    ({"snr_db": 25}, "MER (dB)", 25.0, 0.7),
    ({"phase_noise_deg_rms": 2.0}, "Phase error rms (deg)", 2.0, 0.3),
])
def test_vsa_reads_back_each_iq_impairment(imp, key, want, tol):
    m, _ = _measure(imp)
    assert abs(m[key] - want) < tol, (key, m[key])


def test_frequency_offset_is_snapped_and_reported():
    m, wi = _measure({"freq_offset_hz": 5e3})
    snapped = wi.extra["impairments_applied"]["freq_offset_hz"]
    assert snapped != 5e3 and abs(m["Frequency error (Hz)"] - snapped) < 50


def test_afg_noise_and_spur():
    applied = {}
    c = afg.build("sine", 1600, 64, 2.5e9, bits=16, applied=applied,
                  impairments={"snr_db": 40, "spur_freq_hz": 310e6, "spur_dbc": -50})
    x = c / 32767.5 - 1
    db = 20 * np.log10(np.abs(np.fft.rfft(x * np.blackman(x.size))) + 1e-12)
    db -= db.max()
    f = np.fft.rfftfreq(x.size, 1 / 2.5e9)
    assert abs(db[np.argmin(abs(f - applied["spur_freq_hz"]))] + 50) < 1.5
    assert applied["snr_db"] == 40


def _tool(id_, name, inp):
    return NS(type="tool_use", id=id_, name=name, input=inp)


class FakeClient:
    def __init__(self, turns):
        self.turns = iter(turns)
        self.messages = self

    def create(self, **kw):
        return NS(content=next(self.turns))


