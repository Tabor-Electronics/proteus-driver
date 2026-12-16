"""CProteusAdmin construction across pythonnet versions (no .NET needed)."""
from proteus_driver.transport import tep_admin


class Py2Style:
    """pythonnet 2: a Python function is accepted as the delegate."""

    def __init__(self, cb):
        self.cb = cb


class Py3Style:
    """pythonnet 3: a bare function is rejected; None (null delegate) is accepted."""

    def __init__(self, cb):
        if callable(cb) and not isinstance(cb, Delegate):
            raise TypeError("No method matches given arguments for CProteusAdmin..ctor")
        self.cb = cb


class Delegate:
    def __init__(self, func):
        self.func = func


def on_log(sender, e):
    pass


def test_pythonnet2_passes_function():
    assert tep_admin._make_admin(Py2Style, on_log).cb is on_log


def test_pythonnet3_wraps_in_delegate(monkeypatch):
    monkeypatch.setattr(tep_admin, "_delegate_for", lambda cls, f: Delegate(f))
    a = tep_admin._make_admin(Py3Style, on_log)
    assert isinstance(a.cb, Delegate) and a.cb.func is on_log


def test_falls_back_to_no_callback(monkeypatch):
    def broken(cls, f):
        raise RuntimeError("delegate type not found")
    monkeypatch.setattr(tep_admin, "_delegate_for", broken)
    assert tep_admin._make_admin(Py3Style, on_log).cb is None


class FakeAdmin:
    def __init__(self):
        self.calls = []

    def Close(self):
        self.calls.append("Close")

    def Dispose(self):
        self.calls.append("Dispose")

    def CloseInstrument(self, instr_id):
        self.calls.append("CloseInstrument")


class FakeInst:
    InstrId = 1


def test_close_disposes_admin_once():
    t = tep_admin.TepAdminTransport.__new__(tep_admin.TepAdminTransport)
    admin = FakeAdmin()
    t._admin, t._inst = admin, FakeInst()
    t.close()
    t.close()                                    # second close (atexit) does nothing
    assert admin.calls == ["CloseInstrument", "Close", "Dispose"]
    assert t._admin is None and t._inst is None
