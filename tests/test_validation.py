from pcb_ai.models import Design
from pcb_ai.validation import has_errors, validate_design


def sample_design():
    return Design.from_dict({
        "name": "test",
        "board": {"width_mm": 20, "height_mm": 20, "layers": 2},
        "components": [
            {"reference": "R1", "value": "10k", "footprint": "R_0603",
             "pins": [{"number": "1", "name": "A"}, {"number": "2", "name": "B"}]},
            {"reference": "U1", "value": "IC", "footprint": "SOIC-8",
             "pins": [{"number": "1", "name": "IN"}, {"number": "2", "name": "GND"}]},
        ],
        "nets": [
            {"name": "SIGNAL", "nodes": [{"ref": "R1", "pin": "1"}, {"ref": "U1", "pin": "1"}]},
            {"name": "GND", "nodes": [{"ref": "R1", "pin": "2"}, {"ref": "U1", "pin": "2"}]},
        ],
    })


def test_valid_connected_design_has_no_errors():
    assert not has_errors(validate_design(sample_design()))


def test_unknown_pin_is_reported():
    design = sample_design()
    design.nets[0] = type(design.nets[0])("SIGNAL", (("R1", "99"), ("U1", "1")))
    assert "NET_UNKNOWN_PIN" in {i.code for i in validate_design(design)}


def test_pin_cannot_belong_to_two_nets():
    design = sample_design()
    design.nets.append(type(design.nets[0])("SHORT", (("R1", "1"), ("U1", "2"))))
    assert "PIN_MULTI_NET" in {i.code for i in validate_design(design)}
