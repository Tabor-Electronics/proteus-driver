"""Task tables: play segments in a sequence, with loops, and trigger the digitizer from it.

A task table is a list of tasks. Each task plays one segment `loops` times, then jumps to
its `next` task. The table loops for as long as the output is on, so a pulse train is two
segments ("on" and "off") and a table that alternates between them:

    from proteus_driver import Proteus
    from proteus_driver.tasks import Task, write_task_table

    with Proteus.connect("sim") as p:
        ...                                             # upload segments 1 (on) and 2 (off)
        write_task_table(p, 1, [
            Task(segment=1, digitizer_trigger=True),    # the pulse; starts a capture
            Task(segment=2, loops=10),                  # the gap: 10 x the off segment
        ])

`digitizer_trigger=True` makes the task fire the digitizer's TASK trigger inside the
instrument, so captures set to `trigger="TASK1"` start exactly at that task: a fixed time
reference for measuring delays (radar, cable length).

The command sequence (:TASK:COMP:LENG, :SEL, :SEGM, :LOOP, :DTR, :NEXT1, :WRITE, then
:SOUR:FUNC:MODE TASK) is the one used in Tabor's pulse-modulation examples on an AWT.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Task:
    segment: int                     # segment to play
    loops: int = 1                   # how many times to play it
    next: int | None = None          # task to go to afterwards (1-based); None = the next one,
                                     # and after the last task, back to the first
    digitizer_trigger: bool = False  # fire the digitizer's TASK trigger when this task starts


def write_task_table(inst, channel: int, tasks: list[Task]) -> dict:
    """Write a task table to a channel and switch the channel to play it.

    The segments must already be in the channel's memory (afg.play_samples, rf.upload_iq).
    Every command is checked with :SYST:ERR?, so a refusal names the command.

    >>> import numpy as np
    >>> from proteus_driver import Proteus
    >>> from proteus_driver.rf import upload_iq
    >>> with Proteus.connect("sim") as p:
    ...     _ = upload_iq(p, 1, np.full(2048, 1 + 1j), segment=1)    # on
    ...     _ = upload_iq(p, 1, np.zeros(1024), segment=2)            # off
    ...     write_task_table(p, 1, [Task(1, digitizer_trigger=True), Task(2, loops=3)])
    {'channel': 1, 'tasks': 2, 'mode': 'TASK'}
    """
    from .afg import _check

    if not tasks:
        raise ValueError("a task table needs at least one task")
    n = len(tasks)
    for i, t in enumerate(tasks, 1):
        if t.loops < 1:
            raise ValueError(f"task {i}: loops must be 1 or more")
        if t.next is not None and not 1 <= t.next <= n:
            raise ValueError(f"task {i}: next={t.next} is not a task (1..{n})")

    def wr(cmd: str) -> None:
        inst.write(cmd)
        _check(inst, cmd)

    with inst.lock:
        inst.write("*CLS")
        wr(f":INST:CHAN {channel}")
        wr(f":TASK:COMP:LENG {n}")
        for i, t in enumerate(tasks, 1):
            wr(f":TASK:COMP:SEL {i}")
            wr(f":TASK:COMP:SEGM {t.segment}")
            wr(f":TASK:COMP:LOOP {t.loops}")
            if t.digitizer_trigger:
                wr(":TASK:COMP:DTR ON")
            wr(f":TASK:COMP:NEXT1 {t.next or (i % n + 1)}")
        wr(":TASK:COMP:WRITE")
        wr(":SOUR:FUNC:MODE TASK")
    return {"channel": channel, "tasks": n, "mode": "TASK"}
