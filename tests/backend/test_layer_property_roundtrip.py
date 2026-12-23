# Copyright (C) 2023 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Regression tests for layer properties passing through the REST API."""

import copy
import importlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from ansys.aedt.toolkits.electronic_transformer.backend.api import ToolkitBackend
from ansys.aedt.toolkits.electronic_transformer.common.validation import Validation

pytestmark = [pytest.mark.frontend]


@pytest.fixture
def client(monkeypatch):
    with monkeypatch.context() as context:
        context.setattr(sys, "argv", [sys.argv[0]])
        run_backend = importlib.import_module("ansys.aedt.toolkits.electronic_transformer.backend.run_backend")
    from ansys.aedt.toolkits.common.backend import rest_api

    backend = ToolkitBackend()
    monkeypatch.setattr(rest_api, "toolkit_api", backend)
    monkeypatch.setattr(run_backend, "toolkit_api", backend)
    monkeypatch.setattr(run_backend.app, "testing", True)
    with run_backend.app.test_client() as client:
        yield client


def load_input(name):
    return json.loads((Path(__file__).parent / "json_files" / name).read_text(encoding="utf-8"))


def put_properties(client, data):
    for key, value in data.items():
        response = client.put("/properties", json={key: value})
        assert response.status_code == 200, response.get_json()


def test_module_import_does_not_initialize_common_rest_api():
    script = (
        "import runpy, sys; "
        "runpy.run_path(sys.argv[1]); "
        "assert 'ansys.aedt.toolkits.common.backend.rest_api' not in sys.modules"
    )
    result = subprocess.run([sys.executable, "-c", script, __file__], capture_output=True, text=True, check=False)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize("conductor_type", ["Circular", "Litz"])
def test_wound_layer_properties_round_trip(client, conductor_type):
    data = load_input("RM_wound_circular.json")
    layer = data["winding"]["layers"]["layer_1"]
    layer["turns"]["quantity"] = 1
    layer["conductor"]["diameter"] = 1
    if conductor_type == "Litz":
        layer["conductor"].update(type="Litz", strand_diameter=0.1, strand_number=40)
    for number in (2, 3):
        data["winding"]["layers"][f"layer_{number}"] = copy.deepcopy(layer)
    data["circuit"]["connections"] = {str(number): {str(number): "Layer"} for number in (1, 2, 3)}
    data["circuit"]["side_loads"] = [1e-6, 1, 1]

    put_properties(client, data)
    serialized = client.get("/properties").get_json()
    assert all("board_thickness" not in layer for layer in serialized["winding"]["layers"].values())
    response = client.get("/validate_model")
    assert response.status_code == 200, response.get_json()
    serialized = client.get("/properties").get_json()
    assert all("board_thickness" not in layer for layer in serialized["winding"]["layers"].values())


def test_planar_board_thickness_round_trip(client):
    data = load_input("EI_planar_rectangular.json")
    data["bobbin"]["board_thickness"] = 0.1
    data["winding"]["layers"]["layer_2"]["board_thickness"] = 0
    data["winding"]["layers"]["layer_3"]["board_thickness"] = 0.2
    put_properties(client, data)

    response = client.get("/validate_model")
    assert response.status_code == 200, response.get_json()
    layers = client.get("/properties").get_json()["winding"]["layers"]
    assert layers["layer_1"]["insulation_thickness"] == 0.1
    assert layers["layer_2"]["insulation_thickness"] == 0
    assert layers["layer_3"]["insulation_thickness"] == 0.2


def test_invalid_layer_property_returns_error_without_stopping_backend(client):
    data = load_input("RM_wound_circular.json")
    data["winding"]["layers"]["layer_1"]["board_thickness"] = -1
    put_properties(client, data)
    response = client.get("/validate_model")
    assert response.status_code == 400
    assert "winding.layers.layer_1.board_thickness" in response.get_json()
    assert client.get("/health").status_code == 200


def test_json_file_explicit_null_board_thickness_is_invalid():
    data = load_input("RM_wound_circular.json")
    data["winding"]["layers"]["layer_1"]["board_thickness"] = None
    with pytest.raises(ValueError, match=r"winding\.layers\.layer_1\.board_thickness"):
        Validation().validate_json(data)


def test_loading_new_file_replaces_old_layers(tmp_path):
    data = load_input("EI_planar_rectangular.json")
    path = tmp_path / "input.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    backend = ToolkitBackend()
    backend.load_properties_from_json(path)
    assert len(backend.properties.winding.layers) > 1
    data["winding"]["layers"] = {"layer_1": data["winding"]["layers"]["layer_1"]}
    path.write_text(json.dumps(data), encoding="utf-8")
    backend.load_properties_from_json(path)
    assert list(backend.properties.winding.layers) == ["layer_1"]


@pytest.mark.parametrize("layer_type", ["Wound", "Planar"])
def test_legacy_global_spacing_survives_rest_serialization(client, layer_type):
    filename = "RM_wound_circular.json" if layer_type == "Wound" else "EI_planar_rectangular.json"
    data = load_input(filename)
    data["winding"]["layer_spacing"] = 0.02
    if layer_type == "Planar":
        data["bobbin"]["board_thickness"] = 0.0
        for layer in data["winding"]["layers"].values():
            layer["board_thickness"] = 0.0
    for layer in data["winding"]["layers"].values():
        layer.pop("spacing_after", None)
    put_properties(client, data)

    serialized = client.get("/properties").get_json()
    assert all("spacing_after" not in layer for layer in serialized["winding"]["layers"].values())
    response = client.get("/validate_model")
    assert response.status_code == 200, response.get_json()
    serialized = client.get("/properties").get_json()
    layers = list(serialized["winding"]["layers"].values())
    if layer_type == "Planar":
        assert [layer["insulation_thickness"] for layer in layers] == pytest.approx([0.0] + [0.02] * (len(layers) - 1))
    else:
        assert all(layer["spacing_after"] == pytest.approx(0.02) for layer in layers)
