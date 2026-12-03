import pytest

from snap_panel.parse.common import printed_int


@pytest.mark.parametrize(
    "cell, value",
    [("0", 0), ("7", 7), ("531", 531), ("16746", 16746), ("16,746", 16746), ("1,036,941", 1036941), ("007", 7)],
)
def test_printed_int_reads_bare_and_grouped_digits(cell, value):
    assert printed_int(cell) == value


@pytest.mark.parametrize("cell", ["", " ", "16,74", "1,6746", "16,746,", ",746", "16.0", "16,746.00", "-16", "+16", "1e3", "16 746", "$16,746", "n/a", "١٦", "0,123", "000,123", "01,234"])
def test_printed_int_refuses_anything_else(cell):
    assert printed_int(cell) is None


def test_printed_int_takes_one_dollar_sign_only_when_asked():
    assert printed_int("$324,697,292", dollars=True) == 324697292
    assert printed_int("$86748", dollars=True) == 86748
    assert printed_int("86,748", dollars=True) == 86748
    assert printed_int("$324,697,292") is None
    for cell in ("$$86,748", "86,748$", "$ 86,748", "$", "-$86,748", "$86,748.00"):
        assert printed_int(cell, dollars=True) is None
