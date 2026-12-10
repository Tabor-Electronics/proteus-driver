"""In-memory Proteus simulator — lets everyone develop and run tests without hardware.

It keeps a dict of last-set values per (channel, header) so set/query round-trips
behave like the instrument. Extend `RESPONSES` when you need a richer fake.
"""
from __future__ import annotations

import re

import numpy as np

from .base import ScpiError, ScpiResult, Transport

RESPONSES = {
    "*IDN?": "Tabor Electronics,P2584M,000000000,1.240.36 (simulated)",
    "*OPT?": "SIM",
    ":SYST:ERR?": '0, "no error"',
    ":SYST:TEMP?": "45.0",
    "*OPC?": "1",
    ":INST:CHAN?": "1",
    ":SYST:INF:DAC?": "M0",          # 16-bit DAC at every rate, as a real P9484M reports
}

# Simulator assumptions (not hardware data): RX full scale per range, DDC decimation
SIM_DDC_DECIMATION = 16
DDC_MID = 16384
# Simulator assumption: full-scale RX input (Vpp) per range. Not hardware data.
_RANGE_VPP = {"HIGH": 1.0, "MED": 0.6, "LOW": 0.25}

_HDR = re.compile(r"^\s*([:*]?[A-Za-z][A-Za-z0-9:]*)\s*(.*)$")   # digits allowed: :NCO:CFR1


class SimulatedTransport(Transport):
    description = "Simulator"

    def __init__(self, model: str = "P2584M", channels: int = 4,
                 loopback: dict[int, int] | None = None):
        """loopback: which TX channel each RX input is cabled to; default TX 1 -> RX 1 and
        TX 2 -> RX 2. For TX 3 cabled to RX 1: loopback={1: 3}."""
        self.model, self.channels = model, channels
        self.loopback = {1: 1, 2: 2, **(loopback or {})}
        self._open = False
        self.state: dict[tuple[int, str], str] = {}
        self.channel = 1
        self.segments: dict[int, bytes] = {}
        self.seg_bits: dict[int, int] = {}
        self.history: list[str] = []  # handy in tests
        # digitizer (AWT) state: input n is looped back from AWG channel n
        self.dig = {"freq": 5.4e9, "chan": 1, "frames": 1, "length": 19200, "range": "HIGH",
                    "ddc": "REAL", "ddc_cf": {1: 1e9, 2: 1e9}}
        self._rng = np.random.default_rng(1)
        # task tables per channel: composer rows being edited, and the table written to the channel
        self.task_comp: dict[int, dict] = {}
        self.task_table: dict[int, list[dict]] = {}

    def open(self) -> None:
        self._open = True

    def close(self) -> None:
        self._open = False

    @property
    def is_open(self) -> bool:
        return self._open

    def send_scpi(self, cmd: str) -> ScpiResult:
        if not self._open:
            raise ScpiError("simulator not open")
        self.history.append(cmd)
        out = ""
        for part in cmd.split(";"):
            out = self._one(part.strip())
        return ScpiResult(out)

    def _one(self, cmd: str) -> str:
        if cmd in RESPONSES:
            return RESPONSES[cmd]
        m = _HDR.match(cmd)
        if not m:
            raise ScpiError(f"bad command {cmd!r}")
        hdr, arg = m.group(1).upper(), m.group(2).strip()
        if arg.startswith("?"):  # ':VOLT?' -> hdr=':VOLT', arg='?'; ':INST:CHAN? MAX' -> arg='? MAX'
            hdr, arg = hdr + "?", arg[1:].strip()
        if hdr in (":INST:CHAN", ":INST:SEL", ":INST:CHAN?", ":INST:SEL?"):
            if hdr.endswith("?") and arg.upper().startswith("MAX"):
                return str(self.channels)
            if hdr.endswith("?") or not arg:
                return str(self.channel)
            ch = int(arg)
            if not 1 <= ch <= self.channels:
                raise ScpiError(f"channel {ch} out of range")
            self.channel = ch
            return ""
        if hdr.startswith(":DIG"):
            return self._dig(hdr, arg)
        if hdr.startswith(":TASK:COMP"):
            return self._task(hdr, arg)
        if hdr.endswith("?"):
            return self.state.get((self.channel, hdr[:-1]), "0")
        if arg.endswith("?"):  # e.g. ':VOLT MAX?'
            return "1.2" if "MAX" in arg.upper() else "0"
        self.state[(self.channel, hdr)] = arg
        return ""

    def write_binary(self, header: str, data: bytes) -> ScpiResult:
        self.history.append(f"{header}<{len(data)} bytes>")
        seg = int(self.state.get((self.channel, ":TRAC:SEL"), "1"))
        self.segments[seg] = bytes(data)
        # sample size follows the DAC mode the simulator reports (M0 = 16-bit, M1 = 8-bit)
        self.seg_bits[seg] = 8 if RESPONSES.get(":SYST:INF:DAC?") == "M1" else 16
        return ScpiResult("")

    def read_binary(self, cmd: str, num_bytes: int) -> bytes:
        self.history.append(cmd)
        if cmd.upper().startswith(":DIG:DATA:READ"):
            if self.dig["ddc"] == "COMP":
                return self._capture_ddc(num_bytes // 4).astype("<u4").tobytes()
            return self._capture(num_bytes // 2).astype("<u2").tobytes()
        return bytes(num_bytes)

    # -- task table ------------------------------------------------------------
    def _task(self, hdr: str, arg: str) -> str:
        """Task composer: :TASK:COMP:LENG n, :SEL i, :SEGM s, :LOOP n, :NEXT1 j, :DTR ON, :WRITE."""
        comp = self.task_comp.setdefault(self.channel, {"len": 0, "sel": 1, "rows": {}})
        key = hdr[len(":TASK:COMP"):].lstrip(":")
        if key == "LENG" and arg:
            comp["len"], comp["rows"] = int(arg), {}
        elif key == "SEL" and arg:
            comp["sel"] = int(arg)
        elif key == "WRITE":
            n = comp["len"]
            if n < 1:
                raise ScpiError(":TASK:COMP:WRITE with no tasks (set :TASK:COMP:LENG first)")
            rows = []
            for i in range(1, n + 1):
                r = comp["rows"].get(i, {})
                rows.append({"segm": int(r.get("SEGM", 1)), "loop": int(r.get("LOOP", 1)),
                             "next": int(r.get("NEXT1", i % n + 1)),
                             "dtr": str(r.get("DTR", "OFF")).upper() in ("ON", "1")})
            self.task_table[self.channel] = rows
        elif key.endswith("?"):
            return str(comp["rows"].get(comp["sel"], {}).get(key[:-1], "0"))
        elif arg:
            comp["rows"].setdefault(comp["sel"], {})[key] = arg
        return ""

    def _playing(self, ch: int) -> tuple[bytes | None, int, int | None]:
        """The samples channel `ch` is looping: one segment, or the task table played through
        once (each task's segment repeated `loop` times, following NEXT1 back to task 1).
        Also returns where the first task with a digitizer trigger (DTR) starts, in bytes."""
        mode = (self.state.get((ch, ":SOUR:FUNC:MODE")) or self.state.get((ch, ":FUNC:MODE"))
                or "").upper()
        table = self.task_table.get(ch)
        if mode.startswith("TASK") and table:
            parts, i, pos, trig = [], 1, 0, None
            for _ in range(1000):
                row = table[i - 1]
                if row["segm"] not in self.segments:
                    return None, 16, None
                if row["dtr"] and trig is None:
                    trig = pos
                chunk = self.segments[row["segm"]] * row["loop"]
                parts.append(chunk)
                pos += len(chunk)
                i = row["next"] if 1 <= row["next"] <= len(table) else 1
                if i == 1:
                    break
            return b"".join(parts), self.seg_bits.get(table[0]["segm"], 16), trig
        seg = int(self.state.get((ch, ":FUNC:MODE:SEGM"), "0") or 0)
        if seg not in self.segments:
            return None, 16, None
        return self.segments[seg], self.seg_bits.get(seg, 16), None

    def _start(self, length: int, trig_bytes: int | None, bytes_per_sample: int) -> float:
        """Where a capture starts in the loop, in samples: at the task's digitizer trigger when
        the digitizer triggers from a task, otherwise anywhere (free-running)."""
        if self.dig.get("trig", "CPU").startswith("TASK") and trig_bytes is not None:
            return trig_bytes / bytes_per_sample
        return self._rng.uniform(0, length)

    # -- digitizer -------------------------------------------------------------
    def _dig(self, hdr: str, arg: str) -> str:
        d = self.dig
        if hdr == ":DIG:DATA:SIZE?":   # DDC complex: 32-bit words (sim assumption)
            return str(d["frames"] * d["length"] * (4 if d["ddc"] == "COMP" else 2))
        if hdr == ":DIG:DDC:DEC?":
            return str(SIM_DDC_DECIMATION)
        if hdr == ":DIG:DDC:MODE" and arg:
            d["ddc"] = arg.upper()[:4]
        if hdr.startswith(":DIG:DDC:CFR") and arg and hdr[-1].isdigit():
            d["ddc_cf"][int(hdr[-1])] = float(arg)
        if hdr in (":DIG:TRIG:SOURCE", ":DIG:TRIG:SOUR") and arg:
            d["trig"] = arg.upper()
            return ""
        if hdr in (":DIG:TRIG:SOURCE?", ":DIG:TRIG:SOUR?"):
            return d.get("trig", "CPU")
        if hdr == ":DIG:FREQ?":
            return repr(d["freq"])
        if hdr == ":DIG:CHAN:RANG?":
            return d["range"]
        if hdr == ":DIG:FREQ" and arg:
            d["freq"] = float(arg)
        elif hdr in (":DIG:CHAN:SEL", ":DIG:CHAN") and arg:
            d["chan"] = int(arg.upper().replace("CH", ""))
        elif hdr == ":DIG:CHAN:RANG":
            d["range"] = arg.upper()[:4].replace("MEDI", "MED")
        elif hdr in (":DIG:ACQUIRE:FRAM:DEF", ":DIG:ACQ:FRAM:DEF", ":DIG:ACQ:DEF"):
            frames, length = (int(v) for v in arg.split(","))
            d["frames"], d["length"] = frames, length
        return ""

    def _capture(self, n: int) -> np.ndarray:
        """What a loopback cable from a TX channel to this digitizer input would show."""
        d = self.dig
        ch = self.loopback.get(d["chan"], d["chan"])
        noise = self._rng.normal(0, 2.0, n)
        st = lambda h, default: self.state.get((ch, h), default)
        data, bits, trig = self._playing(ch)
        if st(":OUTP", "OFF").upper() not in ("ON", "1") or data is None:
            return np.clip(np.round(2048 + noise), 0, 4095).astype(np.uint16)
        awg_rate = float(st(":FREQ:RAST", "2.5e9"))
        vpp = float(st(":VOLT", "0.5"))
        if st(":SOUR:MODE", "").upper().startswith("DUC"):
            # IQ mode: the DAC plays Re{(I + jQ) e^(j 2 pi f_nco t)} = I cos - Q sin
            codes = np.frombuffer(data, dtype="<u2").astype(np.float64) / 32767.5 - 1
            iq = codes[0::2] + 1j * codes[1::2]
            interp = int(re.sub(r"\D", "", st(":SOUR:INT", "X8")) or 8)
            iq_rate = awg_rate / interp
            t0 = self._start(iq.size, trig, 4) / iq_rate
            ts = t0 + np.arange(n) / d["freq"]
            idx = (ts * iq_rate) % iq.size
            k = np.arange(iq.size + 1)
            z = np.interp(idx, k, np.append(iq.real, iq.real[0])) + \
                1j * np.interp(idx, k, np.append(iq.imag, iq.imag[0]))
            nco = float(st(":SOUR:NCO:CFR1", "1e9"))
            v = np.clip((z * np.exp(2j * np.pi * nco * ts)).real, -1, 1) * vpp / 2
        else:
            if bits == 8:
                wave = np.frombuffer(data, dtype=np.uint8).astype(np.float64) / 127.5 - 1.0
            else:
                wave = np.frombuffer(data, dtype="<u2").astype(np.float64) / 32767.5 - 1.0
            # free-running: random start each capture; task-triggered: at the trigger
            start = self._start(len(wave), trig, bits // 8)
            t = (start + np.arange(n) * awg_rate / d["freq"]) % len(wave)
            v = np.interp(t, np.arange(len(wave) + 1), np.append(wave, wave[0])) * vpp / 2
        codes = 2048 + v / (_RANGE_VPP.get(d["range"], 1.0) / 2) * 2048 + noise
        return np.clip(np.round(codes), 0, 4095).astype(np.uint16)

    def _capture_ddc(self, n_words: int) -> np.ndarray:
        """DDC output for a loopback from TX channel N (DUC mode) to RX input N.

        Baseband = TX IQ shifted by (TX NCO - RX NCO), at the RX IQ rate, with a random
        time and phase offset per capture, a little noise and a small RX LO leakage.
        """
        d = self.dig
        ch = self.loopback.get(d["chan"], d["chan"])
        n = n_words // 2
        st = lambda h, default: self.state.get((ch, h), default)
        rx_rate = d["freq"] / SIM_DDC_DECIMATION
        noise = (self._rng.normal(0, 1, n) + 1j * self._rng.normal(0, 1, n)) * 10 ** (-55 / 20)
        y = noise + 0.0015                                     # LO leakage, about -50 dBc
        data, _, trig = self._playing(ch)
        duc = st(":SOUR:MODE", "").upper().startswith("DUC")
        if duc and st(":OUTP", "OFF").upper() in ("ON", "1") and data is not None:
            codes = np.frombuffer(data, dtype="<u2").astype(np.float64) / 32767.5 - 1
            tx = codes[0::2] + 1j * codes[1::2]
            interp = int(re.sub(r"\D", "", st(":SOUR:INT", "X8")) or 8)
            tx_rate = float(st(":FREQ:RAST", "9e9")) / interp
            df = float(st(":SOUR:NCO:CFR1", "1e9")) - d["ddc_cf"].get(d["chan"], 1e9)
            if abs(df) < rx_rate / 2:
                t = self._start(tx.size, trig, 4) / tx_rate + np.arange(n) / rx_rate
                idx = (t * tx_rate) % tx.size
                k = np.arange(tx.size + 1)
                sig = np.interp(idx, k, np.append(tx.real, tx.real[0])) + \
                    1j * np.interp(idx, k, np.append(tx.imag, tx.imag[0]))
                y = y + 0.5 * sig * np.exp(1j * (2 * np.pi * df * t + self._rng.uniform(0, 2 * np.pi)))
        out = np.empty(2 * n)
        out[0::2] = np.round(y.real * DDC_MID) + DDC_MID
        out[1::2] = np.round(y.imag * DDC_MID) + DDC_MID
        return np.clip(out, 0, 2 * DDC_MID - 1).astype(np.uint32)
