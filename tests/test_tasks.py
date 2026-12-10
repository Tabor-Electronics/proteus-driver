import numpy as np
import pytest

from proteus_driver import Proteus
from proteus_driver.digitizer import ADC_MID, Digitizer, ScopeSettings
from proteus_driver.rf import IQReceiver, set_duc, upload_iq
from proteus_driver.tasks import Task, write_task_table

ON, OFF = 2048, 1024                     # IQ samples: 1.86 us on, 0.93 us off at 1.1 GS/s


def pulse_train(p, ch=1, nco=1e6, gap_loops=1):
    """The AWT_PulseMod setup: full-scale on segment, zero off segment, through the DUC."""
    upload_iq(p, ch, np.full(ON, 1 + 1j), segment=1)
    upload_iq(p, ch, np.zeros(OFF), segment=2)
    set_duc(p, ch, iq_rate=1.1e9, interpolation=8, cf=nco)
    write_task_table(p, ch, [Task(1, digitizer_trigger=True), Task(2, loops=gap_loops)])
    p.write(f":INST:CHAN {ch}")
    p.write(":OUTP ON")


def test_task_table_sends_the_composer_sequence():
    p = Proteus.connect("sim")
    upload_iq(p, 1, np.zeros(64), segment=1)
    n = len(p.t.history)
    write_task_table(p, 1, [Task(1, digitizer_trigger=True), Task(2, loops=10), Task(1, next=1)])
    cmds = [c for c in p.t.history[n:] if not c.startswith(":SYST:ERR")]
    assert cmds == ["*CLS", ":INST:CHAN 1", ":TASK:COMP:LENG 3",
                    ":TASK:COMP:SEL 1", ":TASK:COMP:SEGM 1", ":TASK:COMP:LOOP 1",
                    ":TASK:COMP:DTR ON", ":TASK:COMP:NEXT1 2",
                    ":TASK:COMP:SEL 2", ":TASK:COMP:SEGM 2", ":TASK:COMP:LOOP 10",
                    ":TASK:COMP:NEXT1 3",
                    ":TASK:COMP:SEL 3", ":TASK:COMP:SEGM 1", ":TASK:COMP:LOOP 1",
                    ":TASK:COMP:NEXT1 1",
                    ":TASK:COMP:WRITE", ":SOUR:FUNC:MODE TASK"]


@pytest.mark.parametrize("tasks", [[], [Task(1, loops=0)], [Task(1, next=3)]])
def test_bad_task_tables_are_refused(tasks):
    with pytest.raises(ValueError):
        write_task_table(Proteus.connect("sim"), 1, tasks)


def test_upload_iq_needs_a_multiple_of_32():
    with pytest.raises(ValueError, match="multiple of 32"):
        upload_iq(Proteus.connect("sim"), 1, np.zeros(100))


def test_set_duc_checks_the_rates():
    with pytest.raises(ValueError, match="9 GS/s"):
        set_duc(Proteus.connect("sim"), 1, iq_rate=1.25e9, interpolation=8)


def test_digitizer_rejects_an_unknown_trigger():
    with pytest.raises(ValueError):
        Digitizer(Proteus.connect("sim")).configure(ScopeSettings(trigger="NOW"))


def envelope(codes):
    """Pulse on/off from real ADC samples: is the carrier there, per 0.1 us block."""
    x = np.abs(codes.astype(float) - ADC_MID)
    blocks = x[: x.size // 540 * 540].reshape(-1, 540).max(axis=1)   # 540 samples = 0.1 us
    return blocks > 0.5 * blocks.max()


def test_task_trigger_starts_every_capture_at_the_pulse():
    p = Proteus.connect("sim")
    pulse_train(p, nco=50e6)
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, sample_rate=5.4e9, length=96000, trigger="TASK1"))
    for _ in range(3):
        on = envelope(dig.acquire())
        # 1.86 us on, 0.93 us off, from the very start of the capture, every time
        assert on[:18].all() and not on[19:27].any() and on[28:45].all()


def test_free_running_captures_start_anywhere():
    p = Proteus.connect("sim")
    pulse_train(p, nco=50e6)
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, sample_rate=5.4e9, length=96000, trigger="CPU"))
    starts = {int(np.argmax(~envelope(dig.acquire()))) for _ in range(6)}
    assert len(starts) > 1                      # the pulse lands somewhere different


def test_set_trigger_switches_between_free_run_and_task():
    p = Proteus.connect("sim")
    dig = Digitizer(p)
    dig.configure(ScopeSettings())
    dig.set_trigger("TASK1")
    assert p.query(":DIG:TRIG:SOURCE?") == "TASK1" and dig.settings.trigger == "TASK1"
    dig.set_range("LOW")
    assert dig.settings.range == "LOW"


def test_ddc_capture_follows_the_task_trigger_too():
    p = Proteus.connect("sim")
    pulse_train(p, nco=1e9)
    rx = IQReceiver(p)
    rx.configure(channel=1, cf=1e9, adc_rate=2.25e9, length=960)
    p.write(":DIG:TRIG:SOURCE TASK1")
    a, b = rx.acquire_iq(), rx.acquire_iq()
    assert abs(a[0]) > 0.3 and np.allclose(np.abs(a[:200]), np.abs(b[:200]), atol=0.05)


def test_simulator_loopback_can_be_recabled():
    p = Proteus.connect("sim", loopback={1: 3})
    pulse_train(p, ch=3, nco=50e6)
    dig = Digitizer(p)
    dig.configure(ScopeSettings(channel=1, length=96000, trigger="TASK1"))
    assert envelope(dig.acquire())[:18].all()            # TX 3 arrives on RX 1


def test_iq_receiver_takes_a_task_trigger():
    p = Proteus.connect("sim")
    pulse_train(p, nco=1e9)
    rx = IQReceiver(p)
    rx.configure(channel=1, cf=1e9, adc_rate=2.25e9, length=960, trigger="TASK1")
    assert p.query(":DIG:TRIG:SOURCE?") == "TASK1" and rx.settings.trigger == "TASK1"
    assert abs(rx.acquire_iq()[0]) > 0.3                 # starts on the pulse
    with pytest.raises(ValueError):
        rx.configure(trigger="SOON")
