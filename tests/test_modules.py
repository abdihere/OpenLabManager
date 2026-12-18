from importlib.metadata import EntryPoint
from types import SimpleNamespace

from openlabmanager import modules


def test_discover_loads_good_and_reports_broken(monkeypatch):
    good = SimpleNamespace(name="Trita", version="0.1.1")
    import sys
    sys.modules["fake_trita_module"] = SimpleNamespace(module=good)
    eps = [EntryPoint("trita", "fake_trita_module:module", modules.GROUP),
           EntryPoint("broken", "no_such_package_xyz:module", modules.GROUP)]
    monkeypatch.setattr(modules, "entry_points", lambda group: [e for e in eps if e.group == group])
    found = {m.entry_point: m for m in modules.discover()}
    assert found["trita"].module is good and found["trita"].error is None
    assert found["broken"].module is None and "ModuleNotFoundError" in found["broken"].error
