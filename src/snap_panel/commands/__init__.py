"""One module per source registers that source's `fetch` and `parse` subcommands.

cli.py imports every module in this package and calls its
`register(fetch, parse)` with the two subparser groups, so adding a source adds
a file here and never edits cli.py. Parallel state branches used to collide in
cli.py, and a merge in step 4 silently dropped a `return` line.

A module that has no fetch or no parse command simply does not add one. A
source whose files arrive by hand (fetch/importer.py) also takes the `import`
group: its register is `register(fetch, parse, import_)`, and register_all
passes the third group only to modules that declare it.

A package installed beside this one adds sources of its own through the
`snap_panel.sources` entry point: each names a `register` with the same
signature, and register_plugins calls it the same way.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import pkgutil
from importlib.metadata import entry_points


def register_all(
    fetch: argparse._SubParsersAction, parse: argparse._SubParsersAction, import_: argparse._SubParsersAction | None = None
) -> list[str]:
    """Call register() in every command module, in name order; returns the module names."""
    names = sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))
    for name in names:
        _call(importlib.import_module(f"{__name__}.{name}").register, fetch, parse, import_)
    return names


def register_plugins(
    fetch: argparse._SubParsersAction, parse: argparse._SubParsersAction, import_: argparse._SubParsersAction | None = None
) -> list[str]:
    """Call register() for each `snap_panel.sources` entry point, in name order; returns their names."""
    eps = sorted(entry_points(group="snap_panel.sources"), key=lambda e: e.name)
    for ep in eps:
        _call(ep.load(), fetch, parse, import_)
    return [ep.name for ep in eps]


def _call(register, fetch, parse, import_) -> None:
    if len(inspect.signature(register).parameters) >= 3:
        register(fetch, parse, import_)
    else:
        register(fetch, parse)


def parse_commands() -> set[str]:
    """The names of every `parse` subcommand this package and installed plugins register."""
    sub = argparse.ArgumentParser().add_subparsers()
    fetch, parse, import_ = (sub.add_parser(n).add_subparsers() for n in ("fetch", "parse", "import"))
    register_all(fetch, parse, import_)
    register_plugins(fetch, parse, import_)
    return set(parse.choices)
