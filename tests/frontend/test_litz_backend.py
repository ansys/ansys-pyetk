# -*- coding: utf-8 -*-
#
# Copyright (C) 2023 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""AEDT-free tests for the Litz backend and its JSON contract."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from ansys.aedt.toolkits.electronic_transformer.backend.models import Bobbin
from ansys.aedt.toolkits.electronic_transformer.backend.models import Conductor
from ansys.aedt.toolkits.electronic_transformer.backend.models import Core
from ansys.aedt.toolkits.electronic_transformer.backend.models import Layer
from ansys.aedt.toolkits.electronic_transformer.backend.models import Material
from ansys.aedt.toolkits.electronic_transformer.backend.models import Settings
from ansys.aedt.toolkits.electronic_transformer.backend.models import Winding as WindingProperties
from ansys.aedt.toolkits.electronic_transformer.backend.workflows.winding import Winding
from ansys.aedt.toolkits.electronic_transformer.common.validation import Validation
from ansys.aedt.toolkits.electronic_transformer.ui.common.data_manager import DataManager
from ansys.aedt.toolkits.electronic_transformer.ui.models import GUIProperties

pytestmark = [pytest.mark.frontend]


@pytest.mark.parametrize("conductor_type", ["Litz", "Litz Rectangular"])
def test_unsupported_litz_import_preserves_existing_design(tmp_path, conductor_type):
    source = Path(__file__).parents[1] / "backend" / "json_files" / "RM_wound_circular.json"
    data = json.loads(source.read_text())
    data["winding"]["layers"]["layer_1"]["conductor"]["type"] = conductor_type
    data["json_version"] = "0.3.0"
    path = tmp_path / "litz.json"
    path.write_text(json.dumps(data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    original = manager.gui_properties.model_dump()

    message, valid = manager._import_data_from_json(path)

    assert not valid
    assert message == "Litz designs are not supported by this frontend."
    assert manager.gui_properties.model_dump() == original


@pytest.mark.parametrize("connection", [{}, {"S1": {}}])
def test_litz_empty_side_is_rejected(litz_data, connection):
    litz_data["circuit"]["connections"]["2"] = connection
    with pytest.raises(ValueError, match="Side 2 has no winding layers"):
        Validation().validate_json(litz_data)


@pytest.mark.parametrize("material", ["MissingWire", ""])
def test_litz_missing_material_is_rejected(litz_data, material):
    litz_data["winding"]["layers"]["layer_1"]["conductor"]["material"] = material
    with pytest.raises(ValueError, match="no material properties found for Litz material"):
        Validation().validate_json(litz_data)


@pytest.fixture
def litz_data():
    path = Path(__file__).parents[1] / "backend" / "json_files" / "RM_wound_circular.json"
    data = json.loads(path.read_text())
    conductor = data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.update(type="Litz", strand_diameter=0.1, strand_number=100)
    return data


@pytest.mark.parametrize(
    ("conductor_type", "dimensions", "missing_field"),
    [
        ("Rectangular", {"width": 1.5, "height": 0.8}, "height"),
        ("Circular", {"diameter": 1.5}, "diameter"),
        ("Litz Rectangular", {"width": 1.5, "height": 0.8, "strand_diameter": 0.1, "strand_number": 40}, "width"),
        ("Litz", {"diameter": 1.5, "strand_diameter": 0.1, "strand_number": 40}, "strand_number"),
    ],
)
def test_conductor_schema_requires_type_specific_fields(litz_data, conductor_type, dimensions, missing_field):
    conductor = litz_data["winding"]["layers"]["layer_1"]["conductor"]
    for key in ("diameter", "width", "height", "strand_diameter", "strand_number"):
        conductor.pop(key, None)
    conductor.update(type=conductor_type, **dimensions)
    Validation().validate_json(litz_data)
    del conductor[missing_field]
    with pytest.raises(Exception, match="Invalid input data"):
        Validation().validate_json(litz_data)


def test_solid_conductor_accepts_default_strand_values_from_backend(litz_data):
    conductor = litz_data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.update(type="Circular", diameter=1.0, strand_diameter=0, strand_number=0)
    Validation().validate_json(litz_data)


def test_litz_schema_and_winding_consistency(litz_data):
    validator = Validation()
    validator.validate_json(litz_data)
    data = copy.deepcopy(litz_data)
    data["winding"]["layers"]["layer_2"] = copy.deepcopy(data["winding"]["layers"]["layer_1"])
    data["winding"]["layers"]["layer_2"]["conductor"]["strand_number"] = 50
    data["circuit"]["connections"]["1"] = {"S1": {"1": "Layer", "2": "Layer"}}
    with pytest.raises(ValueError, match="same Litz"):
        validator.validate_json(data)
    data["circuit"]["connections"] = {"1": {"1": "Layer"}, "2": {"2": "Layer"}}
    validator.validate_json(data)
    data["winding"]["layers"]["layer_2"]["conductor"]["strand_diameter"] = 10.0
    with pytest.raises(ValueError, match="strand area"):
        validator.validate_json(data)


def test_planar_design_allows_only_rectangular_litz(litz_data):
    data = copy.deepcopy(litz_data)
    data["winding"]["layer_type"] = "Planar"
    with pytest.raises(ValueError, match="rectangular Litz for a planar"):
        Validation().validate_json(data)
    conductor = data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.pop("diameter")
    conductor.update(type="Litz Rectangular", width=1.5, height=0.8)
    Validation().validate_json(data)


def test_litz_layers_on_side_must_share_material(litz_data):
    data = copy.deepcopy(litz_data)
    data["winding"]["layers"]["layer_2"] = copy.deepcopy(data["winding"]["layers"]["layer_1"])
    data["winding"]["layers"]["layer_2"]["conductor"]["material"] = "Aluminium"
    data["circuit"]["connections"]["1"] = {"S1": {"1": "Layer", "2": "Layer"}}
    with pytest.raises(ValueError, match="same Litz material"):
        Validation().validate_json(data)


def test_litz_missing_connected_layer_reports_error(litz_data):
    litz_data["circuit"]["connections"] = {"1": {"S1": {"3": "Layer"}}}
    with pytest.raises(ValueError, match=r"unknown layer\(s\) 3"):
        Validation().validate_json(litz_data)


@pytest.mark.parametrize("data", [[], {"winding": []}, {"winding": {"layers": []}}])
def test_invalid_non_litz_schema_preserves_original_error(data):
    with pytest.raises(Exception, match="Invalid input data"):
        Validation().validate_json(data)


def test_litz_unconnected_or_duplicated_layer_reports_error(litz_data):
    litz_data["circuit"]["connections"] = {}
    with pytest.raises(ValueError, match="not connected"):
        Validation().validate_json(litz_data)
    litz_data["circuit"]["connections"] = {"1": {"1": "Layer"}, "2": {"1": "Layer"}}
    with pytest.raises(ValueError, match="connected more than once"):
        Validation().validate_json(litz_data)


def test_rectangular_litz_uses_rectangular_profile_and_stranded_excitation():
    from ansys.aedt.toolkits.electronic_transformer.backend.workflows.geometry_common import CoreCrossSection

    app = MagicMock()
    layers = {
        "layer_1": Layer(
            conductor=Conductor(
                type="Litz Rectangular",
                width=2.0,
                height=1.0,
                strand_diameter=0.1,
                strand_number=50,
            )
        )
    }
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    winding.core_cross_section = CoreCrossSection.circular
    winding._Winding__create_sweep_path_circular = MagicMock(return_value="path")
    winding._Winding__create_single_turn(10, 10, 0, 1, 1, profile_width=2, profile_height=1)
    app.modeler.create_rectangle.assert_called_once()
    app.modeler.create_circle.assert_not_called()
    winding.create_excitations()
    assert app.assign_winding.call_args.kwargs["is_solid"] is False


@pytest.mark.parametrize("conductor_type", ["Litz", "Litz Rectangular"])
def test_litz_assigns_materials_and_stranded_excitations(conductor_type):
    app = MagicMock()
    materials = []

    def add_material(name):
        mat = SimpleNamespace(name=name)
        materials.append(mat)
        return mat

    app.materials.add_material.side_effect = add_material
    layers = {
        "layer_1": Layer(conductor=Conductor(type=conductor_type, diameter=2, strand_diameter=0.1, strand_number=50)),
        "layer_2": Layer(conductor=Conductor(type=conductor_type, diameter=2, strand_diameter=0.1, strand_number=50)),
        "layer_3": Layer(conductor=Conductor(type=conductor_type, diameter=2, strand_diameter=0.2, strand_number=20)),
    }
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    objects = [SimpleNamespace(name="Layer1"), SimpleNamespace(name="Layer2_1"), SimpleNamespace(name="Layer3")]
    winding.objects_list_append(objects)
    connections = {"1": {"S1": {"1": "Layer", "2": "Layer"}}, "2": {"3": "Layer"}}
    winding.set_material(Material(name="Copper", conductivity=58e6, mur=1), connections)
    assert [(m.stacking_type, m.wire_type, m.wire_diameter, m.strand_number) for m in materials] == [
        ("Litz Wire", "Round", "0.1mm", 50),
        ("Litz Wire", "Round", "0.2mm", 20),
    ]
    assert app.assign_material.call_count == 2
    app.assign_material.assert_any_call(assignment=objects[:2], material=materials[0].name)
    app.assign_material.assert_any_call(assignment=objects[2:], material=materials[1].name)
    app.eddy_effects_on.assert_called_once_with(assignment=["Layer1", "Layer2_1", "Layer3"], enable_eddy_effects=False)
    winding.create_excitations()
    assert all(call.kwargs["is_solid"] is False for call in app.assign_winding.call_args_list)


@pytest.mark.parametrize(
    ("connections", "message"),
    [
        (None, "requires side connections"),
        ({"1": {"2": "Layer"}}, "unknown winding"),
        ({"1": {"1": "Layer"}, "2": {"1": "Layer"}}, "connected more than once"),
        ({"1": {"S1": {}}}, "no winding layers"),
    ],
)
def test_litz_material_assignment_rejects_invalid_sides(connections, message):
    app = MagicMock()
    layers = {"layer_1": Layer(conductor=Conductor(type="Litz", diameter=2, strand_diameter=0.1, strand_number=50))}
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    winding.objects_list_append([SimpleNamespace(name="Layer1")])
    with pytest.raises(ValueError, match=message):
        winding.set_material(Material(name="Copper", conductivity=58e6, mur=1), connections)
    app.materials.add_material.assert_not_called()


def test_litz_material_assignment_uses_each_side_base_material():
    app = MagicMock()
    created_materials = []

    def add_material(name):
        material = SimpleNamespace(name=name)
        created_materials.append(material)
        return material

    app.materials.add_material.side_effect = add_material
    layers = {
        "layer_1": Layer(conductor=Conductor(type="Litz", material="Copper", strand_diameter=0.1, strand_number=50)),
        "layer_2": Layer(conductor=Conductor(type="Litz", material="Aluminum", strand_diameter=0.1, strand_number=50)),
    }
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    winding.objects_list_append([SimpleNamespace(name="Layer1"), SimpleNamespace(name="Layer2")])
    winding.set_material(
        Material(name="Copper", conductivity=58e6, mur=1),
        {"1": {"1": "Layer"}, "2": {"2": "Layer"}},
        {
            "Copper": Material(name="Copper", conductivity=58e6, mur=1),
            "Aluminum": Material(name="Aluminum", conductivity=35e6, mur=1),
        },
    )
    assert created_materials[0].name.lower().startswith("copper_pyetk_litz_side_1")
    assert created_materials[1].name.lower().startswith("aluminum_pyetk_litz_side_2")
    assert [material.conductivity for material in created_materials] == [58e6, 35e6]


def test_litz_material_assignment_uses_shared_material_properties():
    app = MagicMock()
    created_materials = []

    def add_material(name):
        material = MagicMock()
        material.name = name
        created_materials.append(material)
        return material

    app.materials.add_material.side_effect = add_material
    layers = {
        "layer_1": Layer(conductor=Conductor(type="Litz", material="Copper", strand_diameter=0.1, strand_number=50)),
        "layer_2": Layer(conductor=Conductor(type="Litz", material="Custom", strand_diameter=0.2, strand_number=20)),
    }
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    objects = [SimpleNamespace(name="Layer1"), SimpleNamespace(name="Layer2")]
    winding.objects_list_append(objects)
    copper = Material(name="Copper", conductivity=58e6, mur=1)
    custom = Material(
        name="Custom",
        conductivity=42e6,
        mur=3,
        epsr=2,
        mu_vs_freq=[[1000, 5], [2000, 4]],
        power_ferrite_loss_params={"cm": 1, "x": 2, "y": 3},
    )
    winding.set_material(copper, {"1": {"1": "Layer"}, "2": {"2": "Layer"}}, {"Copper": copper, "Custom": custom})

    first, second = created_materials
    assert first.conductivity == 58e6
    assert first.permeability == 1
    assert second.conductivity == 42e6
    assert second.permeability == f"pwl($Mu_{second.name},Freq)"
    app.create_dataset.assert_called_once_with(name=f"Mu_{second.name}", x=[1000, 2000], y=[5, 4])
    second.set_power_ferrite_coreloss.assert_called_once_with(cm=1, x=2, y=3)
    assert (second.stacking_type, second.wire_type, second.wire_diameter, second.strand_number) == (
        "Litz Wire",
        "Round",
        "0.2mm",
        20,
    )
    assert (winding.material.name, winding.material.conductivity, winding.material.epsr) == ("Custom", 42e6, 2)
    app.assign_material.assert_any_call(assignment=[objects[0]], material=first.name)
    app.assign_material.assert_any_call(assignment=[objects[1]], material=second.name)


def test_litz_material_creation_failure_is_reported():
    app = MagicMock()
    app.materials.add_material.return_value = None
    layers = {"layer_1": Layer(conductor=Conductor(type="Litz", strand_diameter=0.1, strand_number=50))}
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    winding.objects_list_append([SimpleNamespace(name="Layer1")])
    with pytest.raises(RuntimeError, match="Failed to create material"):
        winding.set_material(Material(name="Copper", conductivity=58e6, mur=1), {"1": {"1": "Layer"}})
    app.assign_material.assert_not_called()


def test_solid_material_assignment_still_uses_shared_properties():
    app = MagicMock()
    mat = app.materials.add_material.return_value
    layers = {"layer_1": Layer(conductor=Conductor(type="Circular"))}
    winding = Winding("Windings", app, WindingProperties(layers=layers), Core(), Settings(), Bobbin())
    objects = [SimpleNamespace(name="Layer1")]
    winding.objects_list_append(objects)
    material = Material(name="Copper", conductivity=58e6, mur=1)
    winding.set_material(material)
    app.materials.add_material.assert_called_once_with("Copper_pyETK")
    assert mat.conductivity == 58e6
    assert mat.permeability == 1
    app.assign_material.assert_called_once_with(assignment=objects, material="Copper_pyETK")
