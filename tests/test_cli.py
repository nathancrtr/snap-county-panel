"""Each source registers its own commands; exercise the assembled parser."""

import argparse

import pytest

from snap_panel import cli, commands

FETCH = ["fns", "ny", "census", "census-cb", "census-cities", "sc", "popest", "oh", "abawd", "in", "tx", "ca", "co", "nc", "la",
         "fl", "il", "tn", "nj", "wi", "ms", "or", "mn", "pa", "mo", "sd", "ky", "id", "mt", "va", "md", "al", "ia", "ma", "ut", "ct", "census-ct", "ga", "ks", "vt", "ok"]
PARSE = ["fns", "ny", "sc", "popest", "fns-county", "oh", "abawd", "ca", "co", "nc", "la",
         "fl", "il", "tn", "nj", "wi", "in", "ms", "or", "mn", "az", "tx", "pa", "mi", "mo", "sd", "mt", "va", "md", "al", "ia", "ma", "ut", "ct", "ga", "ks", "hi", "vt", "me"]
IMPORT = ["az", "hi", "me", "mi", "mn", "tx"]


def _groups():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers()
    fetch = sub.add_parser("fetch").add_subparsers()
    parse = sub.add_parser("parse").add_subparsers()
    import_ = sub.add_parser("import").add_subparsers()
    names = commands.register_all(fetch, parse, import_)
    return names, fetch.choices, parse.choices, import_.choices


def test_help_lists_every_subcommand(capsys):
    with pytest.raises(SystemExit) as e:
        cli.main(["--help"])
    assert e.value.code == 0
    out = capsys.readouterr().out
    assert "registry" in out and "fetch" in out and "parse" in out and "build" in out


def test_every_source_is_registered():
    _, fetch, parse, import_ = _groups()
    assert sorted(fetch) == sorted(FETCH)
    assert sorted(parse) == sorted(PARSE)
    assert sorted(import_) == sorted(IMPORT)


def test_import_group_is_optional_for_old_style_modules():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers()
    fetch = sub.add_parser("fetch").add_subparsers()
    parse = sub.add_parser("parse").add_subparsers()
    commands.register_all(fetch, parse)  # no import group: sources that take one get None and add nothing
    assert "mn" in fetch.choices and "az" in parse.choices


def test_every_module_registers_a_command_with_a_function():
    names, fetch, parse, import_ = _groups()
    assert names, "no command modules found"
    for sub in [*fetch.values(), *parse.values(), *import_.values()]:
        assert callable(sub.get_default("func")), sub.prog


def test_two_modules_claiming_one_name_fail_loudly():
    p = argparse.ArgumentParser()
    fetch = p.add_subparsers().add_parser("fetch").add_subparsers()
    fetch.add_parser("sc")
    # argparse raises ArgumentError through Python 3.13 and ValueError from 3.14.
    with pytest.raises((argparse.ArgumentError, ValueError), match="conflicting subparser"):
        fetch.add_parser("sc")


def test_every_subcommands_help_can_be_printed(capsys):
    # Before Python 3.14, argparse finds a stray "%" in a help text only when the text is printed: a
    # command's own line by its group's --help, and its options' by the command's.
    _, *groups = _groups()
    for sub in [sub for group in groups for sub in group.values()]:
        assert sub.format_help().startswith(f"usage: {sub.prog} ")
    for name, group in zip(("fetch", "parse", "import"), groups):
        with pytest.raises(SystemExit) as done:
            cli.main([name, "--help"])
        out = capsys.readouterr().out
        assert done.value.code == 0 and [c for c in group if f"\n    {c} " not in out] == []


def test_state_sources_come_from_the_registry():
    s = cli.state_sources()
    read = {"ca": "06", "co": "08", "fl": "12", "la": "22", "nc": "37", "ny": "36", "tn": "47", "wi": "55"}
    assert {k: s[k] for k in read} == read
    assert "fns_state_monthly" not in s


class _EntryPoint:
    def __init__(self, name, register):
        self.name, self._register = name, register

    def load(self):
        return self._register


def test_an_installed_package_adds_sources_through_the_entry_point(monkeypatch):
    # A package beside this one (the study's inputs) names `register` functions under
    # `snap_panel.sources`; they get the same groups a module in snap_panel/commands/ gets.
    def two(fetch, parse):
        fetch.add_parser("plug-two")
        parse.add_parser("plug-two")

    def three(fetch, parse, import_):
        import_.add_parser("plug-three")

    seen = []

    def fake(group):
        seen.append(group)
        return [_EntryPoint("b", three), _EntryPoint("a", two)] if group == "snap_panel.sources" else []

    monkeypatch.setattr(commands, "entry_points", fake)
    p = argparse.ArgumentParser()
    sub = p.add_subparsers()
    fetch, parse, import_ = (sub.add_parser(n).add_subparsers() for n in ("fetch", "parse", "import"))
    assert commands.register_plugins(fetch, parse, import_) == ["a", "b"]
    assert seen == ["snap_panel.sources"]
    assert "plug-two" in fetch.choices and "plug-two" in parse.choices and "plug-three" in import_.choices


def test_the_cli_calls_the_source_plugins(monkeypatch):
    calls = []
    monkeypatch.setattr(cli, "register_plugins", lambda *groups: calls.append(len(groups)) or [])
    with pytest.raises(SystemExit):
        cli.main(["--help"])
    assert calls == [3]
