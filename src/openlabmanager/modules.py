"""Module loader.

A module is an installed package that declares an entry point in the group
``openlabmanager.modules``, e.g. in its pyproject.toml::

    [project.entry-points."openlabmanager.modules"]
    trita = "biodac.labmodule:module"

The entry point gives an object with at least ``name`` and ``version``. Modules never import
OpenLabManager; they receive IDs (subject, project, session) as parameters.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from importlib.metadata import entry_points
from typing import Any, Protocol, runtime_checkable

GROUP = "openlabmanager.modules"
log = logging.getLogger(__name__)


@runtime_checkable
class Module(Protocol):
    name: str
    version: str


@dataclass
class Loaded:
    entry_point: str
    module: Any = None
    error: str | None = None


def discover() -> list[Loaded]:
    """Load every installed module. A module that fails to load is reported, not fatal."""
    found = []
    for ep in sorted(entry_points(group=GROUP), key=lambda e: e.name):
        try:
            obj = ep.load()
            if not isinstance(obj, Module):
                raise TypeError("needs 'name' and 'version' attributes")
            found.append(Loaded(ep.name, obj))
        except Exception as e:  # a broken module must not stop the program
            log.warning("module %s failed to load: %s", ep.name, e)
            found.append(Loaded(ep.name, error=f"{type(e).__name__}: {e}"))
    return found
