"""RF signal paths on a Proteus AWT: DUC on TX (the VSG) and DDC on RX (the VSA).

    from proteus_driver import Proteus
    from proteus_driver.modulation import generate
    from proteus_driver.rf import VSG, IQReceiver

    with Proteus.connect("lan", host="192.168.1.50") as p:
        w = generate("16QAM", symbol_rate=20e6, iq_rate=1.125e9)
        VSG(p).play(w, channel=1, cf=2.2e9, interpolation=8)          # DAC clock = 9 GS/s
        rx = IQReceiver(p)
        rx.configure(channel=1, cf=2.2e9, adc_rate=2.25e9, length=9600)
        iq = rx.acquire_iq()                                          # complex baseband
        print(rx.iq_rate)

The command sequences follow a DUC/DDC script proven on a P9484M:
  TX: segment written with the DAC at 2.5 GS/s, then :SOUR:MODE DUC, :SOUR:INT,
      :SOUR:IQM ONE, :FREQ:RAST = IQ rate x interpolation, :SOUR:NCO:CFR1.
  RX: :DIG:MODE DUAL, :DIG:DDC:MODE COMP, :DIG:DDC:CFR<n>, :DIG:DDC:CLKS AWG;
      I and Q come back interleaved as offset-binary words (mid-scale 16384).
To check on hardware: the RX word size and the decimation (read from :DIG:DDC:DEC?).
"""
from __future__ import annotations

import re

import numpy as np

from .digitizer import Digitizer, ScopeSettings
from .modulation import IQWaveform

INTERPOLATIONS = (2, 4, 8)

IQ_MAX_RATE = 2.5e9              # IQ samples are uploaded/played at <= 2.5 GS/s (16-bit DAC mode)
DAC_MAX_RATE = 9e9               # DAC clock after interpolation


def check_iq_rates(iq_rate: float, interpolation: int) -> None:
    """IQ rules: IQ rate <= 2.5 GS/s; higher DAC clocks come only from interpolation (<= 9 GS/s).

    Raises ValueError with a hint when a rule is broken:

    >>> check_iq_rates(1.125e9, 8)                # 9 GS/s DAC clock: fine
    >>> check_iq_rates(3e9, 2)
    Traceback (most recent call last):
    ...
    ValueError: IQ sample rate 3 GS/s is above the 2.5 GS/s IQ limit: lower the DAC clock or raise the interpolation; use X4 or more
    """
    if iq_rate > IQ_MAX_RATE * (1 + 1e-9):
        need = next((k for k in INTERPOLATIONS if iq_rate * interpolation / k <= IQ_MAX_RATE), None)
        hint = f"; use X{need} or more" if need else ""
        raise ValueError(f"IQ sample rate {iq_rate / 1e9:g} GS/s is above the 2.5 GS/s IQ limit: "
                         f"lower the DAC clock or raise the interpolation{hint}")
    if iq_rate * interpolation > DAC_MAX_RATE * (1 + 1e-9):
        raise ValueError(f"DAC clock {iq_rate * interpolation / 1e9:g} GS/s is above "
                         f"{DAC_MAX_RATE / 1e9:g} GS/s")


#: last mode each TX channel was put in through this driver: "DIR" (direct) or "DUC" (IQ)
CHANNEL_MODE: dict[int, str] = {}

DDC_MIDSCALE = 16384
DEFAULT_DECIMATION = 16          # used only if :DIG:DDC:DEC? can't be read


def record_length_for(pri: float, adc_rate: float, decimation: int = DEFAULT_DECIMATION,
                      periods: float = 2.5, maximum: int = 2_000_000) -> int:
    """RX record length (multiple of 96) holding `periods` PRIs at the DDC output rate."""
    n = periods * pri * adc_rate / decimation * 2          # x2: I and Q words per sample
    return int(min(maximum, max(960, -(-n // 96) * 96)))


def record_length_for_symbols(symbol_rate: float, adc_rate: float, decimation: int = DEFAULT_DECIMATION,
                              symbols: int = 400, maximum: int = 2_000_000) -> int:
    """RX record length (multiple of 96) holding about `symbols` symbols at the DDC output rate."""
    n = symbols * (adc_rate / decimation) / symbol_rate * 2   # x2: I and Q words per sample
    return int(min(maximum, max(960, -(-n // 96) * 96)))


def _wr(inst, cmd: str) -> None:
    from .afg import _check  # same per-command error check as the AFG
    inst.write(cmd)
    _check(inst, cmd)


def upload_iq(inst, channel: int, w, segment: int | None = None) -> dict:
    """Write one IQ segment (I,Q interleaved, 16-bit) into a channel's memory.

    `w` is an IQWaveform or a complex array (full scale |I|, |Q| = 1). The length must be a
    multiple of 32 IQ samples. The DAC is set to 2.5 GS/s while writing (16-bit mode), so
    upload every segment first, then call set_duc(). VSG.play() does both for one segment.

    >>> import numpy as np
    >>> from proteus_driver import Proteus
    >>> with Proteus.connect("sim") as p:
    ...     upload_iq(p, 1, np.full(2048, 1 + 1j), segment=1)       # a full-scale "on" pulse
    {'channel': 1, 'segment': 1, 'iq_pairs': 2048}
    """
    from .afg import _check
    if not isinstance(w, IQWaveform):
        iq = np.asarray(w, dtype=complex)
        w = IQWaveform(iq=iq, symbols=np.empty(0, complex), modulation="custom",
                       symbol_rate=1.0, iq_rate=1.0, filter="none", alpha=0.0)
    if w.iq.size % 32:
        raise ValueError(f"IQ segment length {w.iq.size} is not a multiple of 32 samples")
    seg = segment or channel
    codes = w.interleaved_codes(16)
    with inst.lock:
        inst.write("*CLS")                       # start with an empty error queue
        _wr(inst, f":INST:CHAN {channel}")
        _wr(inst, ":FREQ:RAST 2.5e9")            # 16-bit DAC mode while writing
        _wr(inst, ":INIT:CONT ON")
        _wr(inst, f":TRAC:DEF {seg},{codes.size}")
        _wr(inst, f":TRAC:SEL {seg}")
        inst.t.write_binary(":TRAC:DATA 0,#", codes.astype("<u2").tobytes())
        _check(inst, f":TRAC:DATA ({codes.size * 2} bytes, interleaved IQ)")
    return {"channel": channel, "segment": seg, "iq_pairs": int(w.iq.size)}


def set_duc(inst, channel: int, iq_rate: float, interpolation: int = 8, cf: float = 1e9,
            six_db: bool = False, _select: bool = True) -> dict:
    """Put a channel in IQ (DUC) mode: interpolation, one interleaved IQ stream, DAC clock
    iq_rate x interpolation, NCO at `cf`. Call after the segments are uploaded.

    >>> from proteus_driver import Proteus
    >>> with Proteus.connect("sim") as p:
    ...     set_duc(p, 3, iq_rate=1.1e9, interpolation=8, cf=2.422e9)
    {'channel': 3, 'dac_rate': 8800000000.0, 'cf': 2422000000.0}
    """
    if interpolation not in INTERPOLATIONS:
        raise ValueError(f"interpolation must be one of {INTERPOLATIONS}")
    check_iq_rates(iq_rate, interpolation)
    with inst.lock:
        if _select:                              # VSG.play has just selected it
            _wr(inst, f":INST:CHAN {channel}")
        _wr(inst, ":SOUR:MODE DUC")
        CHANNEL_MODE[channel] = "DUC"
        _wr(inst, f":SOUR:INT X{interpolation}")
        _wr(inst, ":SOUR:IQM ONE")
        _wr(inst, f":FREQ:RAST {iq_rate * interpolation:.12g}")
        _wr(inst, f":SOUR:NCO:CFR1 {cf:.12g}")
        _wr(inst, f":SOUR:NCO:SIXD1 {'ON' if six_db else 'OFF'}")
    return {"channel": channel, "dac_rate": iq_rate * interpolation, "cf": cf}


class VSG:
    """Plays an IQ waveform through the digital up-converter of one TX channel."""

    def __init__(self, inst):
        self.inst = inst

    def play(self, w: IQWaveform, channel: int = 1, cf: float = 1e9, interpolation: int = 8,
             segment: int | None = None, six_db: bool = False, output: bool = True) -> dict:
        """Upload `w` and play it through the DUC, centred on `cf`.

        The DAC clock is w.iq_rate x interpolation. Every command is checked with :SYST:ERR?,
        so a refusal raises afg.InstrumentError naming the command.

        >>> from proteus_driver import Proteus
        >>> from proteus_driver.modulation import generate
        >>> w = generate("16QAM", symbol_rate=20e6, iq_rate=1.125e9)
        >>> with Proteus.connect("sim") as p:
        ...     VSG(p).play(w, channel=1, cf=2.2e9, interpolation=8)
        {'dac_rate': 9000000000.0, 'iq_pairs': 57600, 'segment': 1}
        """
        if interpolation not in INTERPOLATIONS:
            raise ValueError(f"interpolation must be one of {INTERPOLATIONS}")
        check_iq_rates(w.iq_rate, interpolation)
        with self.inst.lock:
            seg = upload_iq(self.inst, channel, w, segment)["segment"]
            set_duc(self.inst, channel, w.iq_rate, interpolation, cf, six_db, _select=False)
            _wr(self.inst, f":FUNC:MODE:SEGM {seg}")
            if output:
                _wr(self.inst, ":OUTP ON")
        return {"dac_rate": w.iq_rate * interpolation, "iq_pairs": w.iq.size, "segment": seg}

    def stop(self, channel: int = 1) -> None:
        with self.inst.lock:
            self.inst.write(f":INST:CHAN {channel}")
            self.inst.write(":OUTP OFF")


class IQReceiver(Digitizer):
    """Digitizer with the complex DDC on: returns baseband IQ around a centre frequency."""

    def __init__(self, inst):
        super().__init__(inst)
        self.cf = 0.0
        self.decimation = DEFAULT_DECIMATION
        self.decimation_known = False

    @property
    def iq_rate(self) -> float:
        return self.settings.sample_rate / self.decimation if self.settings else 0.0

    def configure(self, channel: int = 1, cf: float = 1e9, adc_rate: float = 2.25e9,
                  length: int = 9600, range: str = "HIGH", trigger: str = "CPU") -> None:
        """length counts I and Q words (2 per complex sample), rounded down to a multiple of 96.
        trigger: CPU (free-running) or TASK1..TASK4 (from a task table), as for the Digitizer."""
        from .digitizer import TRIGGERS
        if channel not in (1, 2):
            raise ValueError("RX channel must be 1 or 2")
        if trigger.upper() not in TRIGGERS:
            raise ValueError(f"trigger must be one of {TRIGGERS}")
        length = int(length) // 96 * 96                  # frame length: multiple of 96
        w = self.inst.write
        with self.inst.lock:
            w(":DIG:INIT OFF")
            w(":DIG:MODE DUAL")
            w(f":DIG:FREQ {adc_rate:.12g}")
            w(f":DIG:CHAN:SEL {channel}")
            w(f":DIG:CHAN:RANG {range.upper()}")
            w(":DIG:DDC:MODE COMP")
            w(f":DIG:DDC:CFR{channel} {cf:.12g}")
            w(f":DIG:DDC:PHAS{channel} 0")
            w(":DIG:DDC:CLKS AWG")
            w(":DIG:CHAN:STATE ENAB")
            w(f":DIG:TRIG:SOURCE {trigger.upper()}")
            w(f":DIG:ACQuire:FRAM:DEF 1,{length}")
            w(":DIG:ACQuire:FRAM:CAPT 1,1")
            w(":DIG:DATA:SEL ALL")
            w(":DIG:DATA:TYPE FRAM")
            self.num_bytes = int(float(self.inst.query(":DIG:DATA:SIZE?")))
            try:
                self.decimation = int(re.sub(r"\D", "", self.inst.query(":DIG:DDC:DEC?")) or 0)
                self.decimation_known = self.decimation > 0
            except Exception:  # noqa: BLE001
                self.decimation_known = False
            if not self.decimation_known:
                self.decimation = DEFAULT_DECIMATION
        if self.num_bytes <= 0:
            raise RuntimeError("digitizer reported a data size of 0 bytes")
        self.cf = cf
        self.settings = ScopeSettings(channel=channel, sample_rate=adc_rate, length=length,
                                      range=range, trigger=trigger.upper())

    def acquire_iq(self) -> np.ndarray:
        """One capture as complex samples at iq_rate, scaled to about +/-1.

        >>> from proteus_driver import Proteus
        >>> with Proteus.connect("sim") as p:
        ...     rx = IQReceiver(p)
        ...     rx.configure(channel=1, cf=2.2e9, adc_rate=2.25e9, length=9600)
        ...     iq = rx.acquire_iq()
        >>> iq.size, rx.iq_rate                      # length counts I and Q words
        (4800, 140625000.0)
        """
        return decode_ddc(self.acquire_raw())


def decode_ddc(raw: bytes) -> np.ndarray:
    """Interleaved I,Q DDC words -> complex samples (scaled to about +/-1).

    Words may arrive as 32-bit (upper half unused) or 16-bit; both are detected.
    Offset-binary data (all values 0..32767) has mid-scale 16384 removed;
    anything else is read as signed 16-bit.
    """
    w32 = np.frombuffer(raw[: len(raw) // 4 * 4], dtype="<u4")
    if w32.size and not np.any(w32 >> 16):
        words = w32.astype(np.int64)
    else:
        words = np.frombuffer(raw[: len(raw) // 2 * 2], dtype="<u2").astype(np.int64)
    if words.size and words.max() < 2 * DDC_MIDSCALE:
        v = words - DDC_MIDSCALE
    else:
        v = words.astype(np.uint16).view(np.int16).astype(np.int64)
    n = v.size // 2
    return (v[0:2 * n:2] + 1j * v[1:2 * n:2]) / DDC_MIDSCALE
