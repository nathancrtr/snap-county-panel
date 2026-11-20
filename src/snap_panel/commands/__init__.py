"""One module per source registers that source's `fetch` and `parse` subcommands.

cli.py imports every module in this package and calls its
`register(fetch, parse)` with the two subparser groups, so adding a source adds
a file here and never edits cli.py. Parallel state branches used to collide in
cli.py, and a merge in step 4 silently dropped a `return` line.

A module that has no fetch or no parse command simply does not add one. A
source whose files arrive by hand (fetch/importer.py) also takes the `import`
group: its register is `register(fetch, parse, import_)`, and register_all
passes the third group only to modules that declare it.
"""

from __future__ import annotations

import argparse
import importlib
import inspect
import pkgutil


def register_all(
    fetch: argparse._SubParsersAction, parse: argparse._SubParsersAction, import_: argparse._SubParsersAction | None = None
) -> list[str]:
    """Call register() in every command module, in name order; returns the module names."""
    names = sorted(m.name for m in pkgutil.iter_modules(__path__) if not m.name.startswith("_"))
    for name in names:
        register = importlib.import_module(f"{__name__}.{name}").register
        if len(inspect.signature(register).parameters) >= 3:
            register(fetch, parse, import_)
        else:
            register(fetch, parse)
    return names
