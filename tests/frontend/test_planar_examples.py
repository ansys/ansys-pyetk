# Copyright (C) 2023 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for the shipped planar examples."""

import json
from pathlib import Path

import pytest

from ansys.aedt.toolkits.electronic_transformer.backend.models import Bobbin
from ansys.aedt.toolkits.electronic_transformer.backend.models import Core
from ansys.aedt.toolkits.electronic_transformer.backend.models import Winding
from ansys.aedt.toolkits.electronic_transformer.common.layers import planar_insulation_thicknesses
from ansys.aedt.toolkits.electronic_transformer.common.validation import Validation
from ansys.aedt.toolkits.electronic_transformer.ui.common.data_manager import DataManager

pytestmark = [pytest.mark.frontend]


@pytest.mark.parametrize("filename", ["EI_planar_rectangular.json", "RM_planar_rectangular.json"])
def test_planar_example_preserves_spacing_and_fits_core(filename):
    path = Path(__file__).parents[1] / "backend" / "json_files" / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    validator = Validation()
    validator.validate_json(data)

    winding = data["winding"]
    assert winding["layer_spacing"] == 0.0
    assert all(layer.get("spacing_after", 0.0) == 0.0 for layer in winding["layers"].values())
    assert data["bobbin"]["board_thickness"] == 0.2
    assert validator.validate_model(Core(**data["core"]), Winding(**winding), Bobbin(**data["bobbin"])) == []


def test_current_planar_fixture_round_trip():
    path = Path(__file__).parent / "versioned_json" / "v0_4_0" / "EI_planar_rectangular.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    Validation().validate_json(data)
    manager = DataManager()
    message, valid = manager._import_data_from_json(path)
    assert valid, message
    manager._update_frontend_properties()
    saved = manager.create_backend_data()
    assert [layer["insulation_thickness"] for layer in saved["winding"]["layers"].values()] == [0.2] * 8
    assert all("spacing_after" not in layer for layer in saved["winding"]["layers"].values())


def test_legacy_planar_spacing_moves_to_next_layer_in_numeric_order():
    layers = {
        "layer_3": {"board_thickness": 0.3, "spacing_after": 9.0},
        "layer_1": {"board_thickness": 0.1, "spacing_after": 0.4},
        "layer_2": {"board_thickness": 0.2, "spacing_after": 0.5},
    }
    assert planar_insulation_thicknesses(layers, 1.0, 0.0) == pytest.approx(
        {"layer_1": 0.1, "layer_2": 0.6, "layer_3": 0.8}
    )


def test_legacy_decimal_addition_does_not_limit_input_precision():
    layers = {
        "layer_1": {"spacing_after": 0.1},
        "layer_2": {"board_thickness": 0.2, "spacing_after": 0.000000000001},
        "layer_3": {"board_thickness": 0.123456789012345},
        "layer_4": {"insulation_thickness": 0.123456789012345},
    }
    assert planar_insulation_thicknesses(layers, 0.2, 0) == {
        "layer_1": 0.2,
        "layer_2": 0.3,
        "layer_3": 0.123456789013345,
        "layer_4": 0.123456789012345,
    }


def test_act_planar_spacing_uses_decimal_addition():
    source = Path(__file__).parent / "act_json" / "demo_PlanarComponents.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    data["winding_definition"]["bobbin_board_thickness"] = "0.2"
    data["winding_definition"]["layer_spacing"] = "0.1"
    manager = DataManager()
    manager._format_input_version(data)
    layers = manager.gui_properties.winding.layers_definition
    assert layers["layer_1"]["insulation_thickness"] == 0.2
    assert layers["layer_2"]["insulation_thickness"] == 0.3


def test_legacy_air_gap_conversion_warns_when_insulation_is_drawn(tmp_path):
    source = Path(__file__).parents[1] / "backend" / "json_files" / "EI_planar_rectangular.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    data["bobbin"]["draw_bobbin"] = True
    data["winding"]["layers"]["layer_1"]["spacing_after"] = 0.1
    source = tmp_path / "legacy.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    message, valid = DataManager()._import_data_from_json(source)
    assert valid
    assert "Legacy air gaps are included in the drawn insulation" in message


@pytest.mark.parametrize("name", ["layer_", "layer_1_invalid"])
def test_invalid_layer_names_are_rejected(name):
    source = Path(__file__).parents[1] / "backend" / "json_files" / "EI_planar_rectangular.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    layers = data["winding"]["layers"]
    layers[name] = layers.pop("layer_1")
    with pytest.raises(ValueError):
        Validation().validate_json(data)


@pytest.mark.parametrize(
    "replacement, removed",
    [("layer", "layer_1"), ("layer_0", "layer_1"), (None, "layer_2")],
)
def test_import_rejects_invalid_or_noncontiguous_layer_ids(tmp_path, replacement, removed):
    source = Path(__file__).parent / "versioned_json" / "v0_4_0" / "EI_planar_rectangular.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    layers = data["winding"]["layers"]
    layer = layers.pop(removed)
    if replacement:
        layers[replacement] = layer
    path = tmp_path / "invalid_layers.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    message, valid = DataManager()._import_data_from_json(path)

    assert not valid
    assert "Invalid JSON configuration" in message
