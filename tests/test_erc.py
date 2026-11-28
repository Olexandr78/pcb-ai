from pcb_ai.erc import run_erc
from pcb_ai.models import Component, Design, Net, Pin


def test_erc_detects_multiple_push_pull_drivers():
    a = Component("U1", "A", "DIP-8", [Pin("1", "OUT", "output")])
    b = Component("U2", "B", "DIP-8", [Pin("1", "OUT", "output")])
    issues = run_erc(Design("two drivers", [a, b],
                            [Net("BUS", (("U1", "1"), ("U2", "1")))]))
    assert any(issue.code == "ERC_MULTIPLE_DRIVERS" for issue in issues)


def test_erc_warns_when_power_input_has_no_power_source():
    a = Component("U1", "IC", "DIP-8", [Pin("1", "VCC", "power_in")])
    b = Component("C1", "100n", "C_0603", [Pin("1", "1"), Pin("2", "2")])
    issues = run_erc(Design("power", [a, b],
                            [Net("VCC", (("U1", "1"), ("C1", "1")))]))
    assert any(issue.code == "ERC_POWER_NOT_DRIVEN" for issue in issues)


def test_erc_accepts_single_output_driving_input():
    a = Component("U1", "MCU", "DIP-8", [Pin("1", "OUT", "output")])
    b = Component("U2", "IC", "DIP-8", [Pin("1", "IN", "input")])
    issues = run_erc(Design("signal", [a, b],
                            [Net("SIGNAL", (("U1", "1"), ("U2", "1")))]))
    assert not any(issue.severity == "error" for issue in issues)
