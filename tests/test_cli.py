"""Each source registers its own commands; exercise the assembled parser."""

import argparse

import pytest

from snap_panel import cli, commands

FETCH = ["fns", "ny", "census", "census-cb", "sc", "popest", "oh", "abawd", "in", "tx", "ca", "co", "nc", "la",
         "fl", "il", "tn", "nj", "wi", "ms", "or", "mn", "pa", "mi", "mo", "sd", "ky", "id", "mt", "va"]
PARSE = ["fns", "ny", "sc", "popest", "fns-county", "oh", "abawd", "ca", "co", "nc", "la",
         "fl", "il", "tn", "nj", "wi", "in", "ms", "or", "mn", "az", "tx", "pa", "mi", "mo", "sd", "mt", "va"]
IMPORT = ["az", "mn", "tx"]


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


@pytest.mark.parametrize("what", FETCH)
def test_fetch_subcommands_parse(what):
    with pytest.raises(SystemExit) as e:
        cli.main(["fetch", what, "--help"])
    assert e.value.code == 0


@pytest.mark.parametrize("what", PARSE)
def test_parse_subcommands_parse(what):
    with pytest.raises(SystemExit) as e:
        cli.main(["parse", what, "--help"])
    assert e.value.code == 0


@pytest.mark.parametrize("what", IMPORT)
def test_import_subcommands_parse(what):
    with pytest.raises(SystemExit) as e:
        cli.main(["import", what, "--help"])
    assert e.value.code == 0


def test_state_sources_come_from_the_registry():
    s = cli.state_sources()
    assert s["ny"] == "36" and s["la"] == "22"
    assert "fns_state_monthly" not in s
