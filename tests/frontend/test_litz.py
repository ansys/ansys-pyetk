# -*- coding: utf-8 -*-
#
# Copyright (C) 2023 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
#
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

"""Tests for Litz input and material assignment."""

import copy
import json
from pathlib import Path
from unittest.mock import MagicMock

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from PySide6.QtWidgets import QComboBox
from PySide6.QtWidgets import QFileDialog
from PySide6.QtWidgets import QLabel
from PySide6.QtWidgets import QLineEdit
from PySide6.QtWidgets import QStackedWidget
from PySide6.QtWidgets import QStyle
from PySide6.QtWidgets import QStyleOptionComboBox
from PySide6.QtWidgets import QTreeWidget
from PySide6.QtWidgets import QTreeWidgetItem
from PySide6.QtWidgets import QWidget
import pytest

from ansys.aedt.toolkits.electronic_transformer.backend.models import Bobbin
from ansys.aedt.toolkits.electronic_transformer.backend.models import Conductor
from ansys.aedt.toolkits.electronic_transformer.backend.models import Core
from ansys.aedt.toolkits.electronic_transformer.backend.models import Layer
from ansys.aedt.toolkits.electronic_transformer.backend.models import Settings
from ansys.aedt.toolkits.electronic_transformer.backend.models import Winding as WindingProperties
from ansys.aedt.toolkits.electronic_transformer.backend.workflows.bobbin import Bobbin as BobbinGeometry
from ansys.aedt.toolkits.electronic_transformer.backend.workflows.winding import Winding
from ansys.aedt.toolkits.electronic_transformer.common.conductors import CONDUCTOR_LABELS
from ansys.aedt.toolkits.electronic_transformer.common.validation import Validation
from ansys.aedt.toolkits.electronic_transformer.ui.common.data_manager import DataManager
from ansys.aedt.toolkits.electronic_transformer.ui.common.data_manager import MissingWindingMaterialError
from ansys.aedt.toolkits.electronic_transformer.ui.models import GUIProperties
from ansys.aedt.toolkits.electronic_transformer.ui.models import Properties
from ansys.aedt.toolkits.electronic_transformer.ui.windows.main import main_menu
from ansys.aedt.toolkits.electronic_transformer.ui.windows.main.main_menu import GeometryMenu
from ansys.aedt.toolkits.electronic_transformer.ui.windows.main.main_menu import WindingTreeDelegate
from ansys.aedt.toolkits.electronic_transformer.ui.windows.main.main_page import Ui_Geometry

pytestmark = [pytest.mark.frontend]


@pytest.fixture
def litz_data():
    path = Path(__file__).parents[1] / "backend" / "json_files" / "RM_wound_circular.json"
    data = json.loads(path.read_text())
    conductor = data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.update(type="Litz", strand_diameter=0.1, strand_number=100)
    return data


@pytest.mark.parametrize(
    ("conductor_type", "dimensions"),
    [
        ("Rectangular", {"width": 1.5, "height": 0.8}),
        ("Circular", {"diameter": 1.5}),
        ("Litz Rectangular", {"width": 1.5, "height": 0.8, "strand_diameter": 0.1, "strand_number": 40}),
        ("Litz", {"diameter": 1.5, "strand_diameter": 0.1, "strand_number": 40}),
    ],
)
def test_open_and_save_dialog_round_trip(conductor_type, dimensions, litz_data, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    monkeypatch.setattr(main_menu, "data_manager", manager)
    monkeypatch.setattr(main_menu, "gui_properties", manager.gui_properties)
    monkeypatch.setattr(main_menu, "fe_properties", manager.properties)

    pages = QStackedWidget()
    columns = QStackedWidget()
    ui = MagicMock()
    ui.load_pages.pages = pages
    ui.left_column.menus.menus = columns

    def add_page(page_type):
        widget = QWidget()
        page_type().setupUi(widget)
        return pages.addWidget(widget)

    ui.add_page.side_effect = add_page
    window = MagicMock()
    window.ui = ui
    menu = GeometryMenu(window)
    menu.build_combo.setCurrentText("Planar")

    litz_data["json_version"] = "0.4.0"
    conductor = litz_data["winding"]["layers"]["layer_1"]["conductor"]
    for key in ("diameter", "width", "height", "strand_diameter", "strand_number"):
        conductor.pop(key, None)
    conductor.update(type=conductor_type, **dimensions)
    layers = litz_data["winding"]["layers"]
    layers["layer_1"]["insulation"] = {"thickness": 0.0, "material": "material_insulation"}
    layers["layer_1"]["spacing_after"] = 0.15
    for number, spacing in ((2, 0.25), (3, 0.45)):
        layers[f"layer_{number}"] = copy.deepcopy(layers["layer_1"])
        layers[f"layer_{number}"]["spacing_after"] = spacing
    litz_data["circuit"]["connections"] = {"1": {"S1": {"1": "Layer", "2": "Layer"}}, "2": {"3": "Layer"}}
    litz_data["circuit"]["side_loads"] = [1e-6, 1e-6]
    if conductor_type in ("Litz", "Litz Rectangular"):
        second_conductor = layers["layer_3"]["conductor"]
        second_conductor.update(material="Aluminium", strand_diameter=0.2, strand_number=20)
        if conductor_type == "Litz":
            second_conductor["diameter"] = 1.6
        else:
            second_conductor.update(width=1.6, height=1.2)
        litz_data["materials"]["Aluminium"] = {"conductivity": 38e6, "mur": 1, "epsr": 1}
    Validation().validate_json(litz_data)
    source = tmp_path / "input.json"
    source.write_text(json.dumps(litz_data))
    target = tmp_path / "saved"
    saved_target = target.with_suffix(".json")
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda **kwargs: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda **kwargs: (str(target), ""))

    menu.example_button_clicked()
    assert menu.cond_type.currentText() == CONDUCTOR_LABELS[conductor_type]
    assert menu.example_name.text() == source.name
    assert menu.conductor_dimension.text() == str(dimensions.get("width", dimensions.get("diameter")))
    if "height" in dimensions:
        assert menu.conductor_height.text() == str(dimensions["height"])
    if "strand_diameter" in dimensions:
        assert menu.strand_diameter.text() == str(dimensions["strand_diameter"])
        assert menu.strand_number.text() == str(dimensions["strand_number"])
    first_side = menu.winding_tree_widget.topLevelItem(0)
    second_side = menu.winding_tree_widget.topLevelItem(1)
    assert float(first_side.child(0).text(3)) == 0.0
    assert [first_side.child(0).text(4), first_side.child(1).text(4), second_side.child(0).text(4)] == [
        "0.15",
        "0.25",
        "--",
    ]
    first_side.child(0).setText(4, "0.35")
    menu.save_button_clicked()
    assert saved_target.is_file()
    saved = json.loads(saved_target.read_text())
    Validation().validate_json(saved)
    assert saved["json_version"] == "0.4.0"
    assert saved["winding"]["layers"]["layer_1"]["insulation"]["thickness"] == 0.0
    assert [saved["winding"]["layers"][f"layer_{n}"]["spacing_after"] for n in (1, 2, 3)] == [0.35, 0.25, 0.45]
    saved_conductor = saved["winding"]["layers"]["layer_1"]["conductor"]
    assert saved_conductor["type"] == conductor_type
    for key, value in dimensions.items():
        assert saved_conductor[key] == value
    if conductor_type in ("Litz", "Litz Rectangular"):
        saved_second_conductor = saved["winding"]["layers"]["layer_3"]["conductor"]
        assert saved_second_conductor["material"] == "Aluminium"
        assert saved_second_conductor["strand_diameter"] == 0.2
        assert saved_second_conductor["strand_number"] == 20
    assert {
        key for key in ("diameter", "width", "height", "strand_diameter", "strand_number") if key in saved_conductor
    } == set(dimensions)
    assert menu.example_name.text() == saved_target.name
    menu.cond_type.setCurrentText(CONDUCTOR_LABELS["Circular" if conductor_type != "Circular" else "Rectangular"])
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda **kwargs: (str(saved_target), ""))
    menu.example_button_clicked()
    assert menu.cond_type.currentText() == CONDUCTOR_LABELS[conductor_type]
    assert menu.conductor_dimension.text() == str(dimensions.get("width", dimensions.get("diameter")))
    first_side = menu.winding_tree_widget.topLevelItem(0)
    second_side = menu.winding_tree_widget.topLevelItem(1)
    assert float(first_side.child(0).text(3)) == 0.0
    assert [first_side.child(0).text(4), first_side.child(1).text(4), second_side.child(0).text(4)] == [
        "0.35",
        "0.25",
        "--",
    ]
    assert second_side.child(0).data(0, Qt.UserRole)["spacing_after"] == 0.45
    if conductor_type in ("Litz", "Litz Rectangular"):
        menu.winding_tree_widget.setCurrentItem(second_side)
        assert menu.cond_material_label.text() == "Conductor Material"
        assert menu.cond_material.currentText() == "Aluminium"
    if "strand_number" in dimensions:
        expected_strand_count = 20 if conductor_type in ("Litz", "Litz Rectangular") else dimensions["strand_number"]
        assert menu.strand_number.text() == str(expected_strand_count)
    pages.close()
    columns.close()
    assert app is not None


def test_rectangular_import_uses_type_when_diameter_is_also_present(litz_data):
    conductor = litz_data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.update(type="Litz Rectangular", width=1.5, height=0.8, diameter=1.0, strand_number=40)
    Validation().validate_json(litz_data)
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.gui_properties.winding.layer_type = "Wound"
    manager._set_layers_from_json(litz_data["winding"]["layers"])
    layer = manager.gui_properties.winding.layers_definition["layer_1"]
    assert layer["conductor_width"] == 1.5
    assert layer["conductor_height"] == 0.8
    assert "conductor_diameter" not in layer


def test_planar_build_offers_only_rectangular_conductor_types():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.cond_type = QComboBox()
    menu.cond_type.addItems(CONDUCTOR_LABELS.values())
    menu.cond_type.setCurrentText(CONDUCTOR_LABELS["Litz"])
    menu._conductor_type_changed = MagicMock()

    def listed_types():
        labels = [menu.cond_type.itemText(i) for i in range(menu.cond_type.count())]
        return [kind for kind, label in CONDUCTOR_LABELS.items() if label in labels]

    menu._restrict_conductor_types(True)
    assert listed_types() == ["Rectangular", "Litz Rectangular"]
    assert menu._conductor_type() == "Rectangular"
    menu._conductor_type_changed.assert_called_once()
    menu.cond_type.setCurrentText(CONDUCTOR_LABELS["Litz Rectangular"])
    menu._restrict_conductor_types(True)
    assert menu._conductor_type() == "Litz Rectangular"
    menu._restrict_conductor_types(False)
    assert listed_types() == list(CONDUCTOR_LABELS)
    assert menu._conductor_type() == "Litz Rectangular"
    assert app is not None


@pytest.mark.parametrize(
    ("field", "value"),
    [("diameter", 0), ("strand_diameter", 0), ("strand_number", 1), ("strand_number", 1.5)],
)
def test_invalid_litz_input_is_reported_on_import(litz_data, tmp_path, field, value):
    litz_data["winding"]["layers"]["layer_1"]["conductor"][field] = value
    path = tmp_path / "invalid.json"
    path.write_text(json.dumps(litz_data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    message, valid = manager._import_data_from_json(path)
    assert not valid
    assert "Invalid Litz configuration" in message


def test_nested_litz_connections_are_flattened(litz_data):
    litz_data["circuit"]["connections"] = {"1": {"S1": {"P2": {"1": "Layer"}}}}
    Validation().validate_json(litz_data)
    assert DataManager()._flatten_connections(litz_data["circuit"]["connections"]) == {"1": ["1"]}


def test_flatten_connections_preserves_existing_direct_entries():
    assert DataManager()._flatten_connections({"1": {"1": "legacy"}}) == {"1": ["1"]}


@pytest.mark.parametrize("connection", [{}, {"S1": {}}])
def test_litz_empty_side_is_rejected_on_validation_and_import(litz_data, tmp_path, connection):
    litz_data["circuit"]["connections"]["2"] = connection
    with pytest.raises(ValueError, match="Side 2 has no winding layers"):
        Validation().validate_json(litz_data)

    path = tmp_path / "empty_side.json"
    path.write_text(json.dumps(litz_data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    message, valid = manager._import_data_from_json(path)
    assert not valid
    assert "Side 2 has no winding layers" in message


@pytest.mark.parametrize("material", ["MissingWire", ""])
def test_litz_missing_material_is_rejected_on_validation_and_import(litz_data, tmp_path, material):
    litz_data["winding"]["layers"]["layer_1"]["conductor"]["material"] = material
    with pytest.raises(ValueError, match="no material properties found for Litz material"):
        Validation().validate_json(litz_data)

    path = tmp_path / "missing_material.json"
    path.write_text(json.dumps(litz_data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    message, valid = manager._import_data_from_json(path)
    assert not valid
    assert "no material properties found for Litz material" in message


def test_invalid_litz_save_reports_error_without_writing(litz_data, tmp_path):
    litz_data["winding"]["layers"]["layer_1"]["conductor"]["strand_diameter"] = 0
    menu = GeometryMenu.__new__(GeometryMenu)
    menu._read_ui_data = MagicMock()
    menu.cond_type = MagicMock()
    menu.cond_type.currentText.return_value = "Litz"
    menu.data_manager = MagicMock()
    menu.data_manager.create_backend_data.return_value = litz_data
    menu.ui = MagicMock()
    path = tmp_path / "invalid.json"
    assert not menu._save_model(path)
    assert not path.exists()
    assert "Invalid Litz configuration" in menu.ui.update_logger.call_args.args[0]


@pytest.mark.parametrize("operation", ["save", "create"])
def test_missing_selected_material_is_reported_without_saving_or_creating(tmp_path, operation):
    menu = GeometryMenu.__new__(GeometryMenu)
    menu._read_ui_data = MagicMock()
    menu.data_manager = MagicMock()
    menu.data_manager._update_frontend_properties.side_effect = MissingWindingMaterialError(
        "No winding material properties found for 'OldWire'."
    )
    menu.ui = MagicMock()
    menu.main_window = MagicMock()
    menu.main_window.settings_menu.aedt_thread.aedt_launched = True
    menu.main_window.backend_busy.return_value = False
    menu.geometry_thread = None
    path = tmp_path / "model.json"
    result = menu._save_model(path) if operation == "save" else menu.geometry_button_clicked()
    assert result is False
    assert not path.exists()
    menu.data_manager.create_backend_data.assert_not_called()
    menu.ui.update_logger.assert_called_with("No winding material properties found for 'OldWire'.")


def test_unknown_selected_material_is_reported_by_data_manager(litz_data):
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    manager._set_layers_from_json(litz_data["winding"]["layers"])
    manager.gui_properties.winding.layers_definition["layer_1"]["conductor_material"] = "OldWire"
    with pytest.raises(MissingWindingMaterialError, match="OldWire"):
        manager._update_frontend_properties()


def test_litz_layer_round_trip(litz_data):
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.gui_properties.winding.layer_type = "Wound"
    manager._set_layers_from_json(litz_data["winding"]["layers"])
    layers = manager.gui_properties.winding.layers_definition
    assert layers["layer_1"]["conductor_diameter"] == 2.05
    assert layers["layer_1"]["strand_diameter"] == 0.1
    assert layers["layer_1"]["strand_number"] == 100
    restored = manager._create_layers_for_backend(layers)["layer_1"]["conductor"]
    assert restored["type"] == "Litz"
    assert restored["diameter"] == 2.05
    assert restored["strand_diameter"] == 0.1
    assert restored["strand_number"] == 100


def test_rectangular_litz_round_trip_and_validation(litz_data, tmp_path):
    conductor = litz_data["winding"]["layers"]["layer_1"]["conductor"]
    conductor.pop("diameter")
    conductor.update(type="Litz Rectangular", width=2.0, height=1.0, strand_diameter=0.1, strand_number=100)
    Validation().validate_json(litz_data)
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.gui_properties.winding.layer_type = "Wound"
    manager._set_layers_from_json(litz_data["winding"]["layers"])
    restored = manager._create_layers_for_backend(manager.gui_properties.winding.layers_definition)["layer_1"][
        "conductor"
    ]
    assert restored["type"] == "Litz Rectangular"
    assert (restored["width"], restored["height"], restored["strand_diameter"], restored["strand_number"]) == (
        2.0,
        1.0,
        0.1,
        100,
    )
    path = tmp_path / "rectangular_litz.json"
    path.write_text(json.dumps(litz_data))
    manager.properties = Properties()
    message, valid = manager._import_data_from_json(path)
    assert valid, message
    manager._update_frontend_properties()
    output = manager.create_backend_data()
    Validation().validate_json(output)
    assert output["json_version"] == manager.supported_json
    assert output["winding"]["layers"]["layer_1"]["conductor"]["type"] == "Litz Rectangular"
    conductor["strand_number"] = 300
    with pytest.raises(ValueError, match="strand area"):
        Validation().validate_json(litz_data)
    conductor.update(width=10, height=0.05, strand_number=2)
    with pytest.raises(ValueError, match="strand diameter exceeds"):
        Validation().validate_json(litz_data)


def test_litz_multi_side_json_round_trip(litz_data, tmp_path):
    second_layer = copy.deepcopy(litz_data["winding"]["layers"]["layer_1"])
    second_layer["conductor"].update(material="Aluminium", diameter=1.5, strand_diameter=0.2, strand_number=20)
    litz_data["winding"]["layers"]["layer_2"] = second_layer
    litz_data["materials"]["Aluminium"] = {"conductivity": 38e6, "mur": 1, "epsr": 1}
    litz_data["circuit"]["connections"] = {"1": {"1": "Layer"}, "2": {"2": "Layer"}}
    litz_data["circuit"]["side_loads"].append(1e-6)
    path = tmp_path / "input.json"
    path.write_text(json.dumps(litz_data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    message, valid = manager._import_data_from_json(path)
    assert valid, message
    assert manager.gui_properties.winding.layer_side_definition == {"1": ["1"], "2": ["2"]}
    manager._update_frontend_properties()
    output = manager.create_backend_data()
    Validation().validate_json(output)
    assert output["materials"]["Aluminium"]["conductivity"] == 38e6
    for layer in ("layer_1", "layer_2"):
        expected = litz_data["winding"]["layers"][layer]["conductor"]
        actual = output["winding"]["layers"][layer]["conductor"]
        for field in ("material", "diameter", "strand_diameter", "strand_number"):
            assert actual[field] == expected[field]


def test_imported_custom_litz_material_round_trip(litz_data, tmp_path):
    second_layer = copy.deepcopy(litz_data["winding"]["layers"]["layer_1"])
    second_layer["conductor"]["material"] = "CustomWire"
    litz_data["winding"]["layers"]["layer_2"] = second_layer
    litz_data["materials"]["CustomWire"] = {"conductivity": 42e6, "mur": 1}
    litz_data["circuit"]["connections"] = {"1": {"1": "Layer"}, "2": {"2": "Layer"}}
    litz_data["circuit"]["side_loads"].append(1e-6)
    path = tmp_path / "custom.json"
    path.write_text(json.dumps(litz_data))
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    message, valid = manager._import_data_from_json(path)
    assert valid, message
    manager._update_frontend_properties()
    output = manager.create_backend_data()
    Validation().validate_json(output)
    assert output["winding"]["layers"]["layer_2"]["conductor"]["material"] == "CustomWire"
    assert output["materials"]["CustomWire"] == {"conductivity": 42e6, "mur": 1}
    manager.gui_properties.winding.conductor_type = "Circular"
    manager.gui_properties.winding.conductor_material = "Copper"
    manager._update_frontend_properties()
    output = manager.create_backend_data()
    assert "CustomWire" not in output["materials"]
    assert output["winding"]["layers"]["layer_2"]["conductor"]["material"] == "Copper"


def test_imported_litz_materials_replaced_on_next_import(litz_data, tmp_path):
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    path = tmp_path / "input.json"
    litz_data["materials"]["Copper"]["conductivity"] = 12345678
    path.write_text(json.dumps(litz_data))
    assert manager._import_data_from_json(path)[1]
    manager._update_frontend_properties()
    assert manager.create_backend_data()["materials"]["Copper"]["conductivity"] == 12345678

    invalid = copy.deepcopy(litz_data)
    invalid["winding"]["layers"]["layer_1"]["conductor"]["strand_number"] = 0
    path.write_text(json.dumps(invalid))
    assert not manager._import_data_from_json(path)[1]
    assert manager._imported_winding_materials["Copper"]["conductivity"] == 12345678

    litz_data["materials"]["Copper"]["conductivity"] = 23456789
    path.write_text(json.dumps(litz_data))
    assert manager._import_data_from_json(path)[1]
    manager._update_frontend_properties()
    assert manager.create_backend_data()["materials"]["Copper"]["conductivity"] == 23456789
    litz_data["winding"]["layers"]["layer_1"]["conductor"]["type"] = "Circular"
    path.write_text(json.dumps(litz_data))
    assert manager._import_data_from_json(path)[1]
    assert not manager._imported_winding_materials


@pytest.mark.parametrize("conductor_type", ["Litz", "Circular"])
def test_reset_design_discards_imported_material_properties(litz_data, tmp_path, conductor_type):
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    litz_data["materials"]["Copper"]["conductivity"] = 12345678
    path = tmp_path / "custom_copper.json"
    path.write_text(json.dumps(litz_data))
    assert manager._import_data_from_json(path)[1]
    layers = copy.deepcopy(manager.gui_properties.winding.layers_definition)

    menu = GeometryMenu.__new__(GeometryMenu)
    menu.data_manager = manager
    menu.gui_properties = manager.gui_properties
    menu._write_ui_data = MagicMock()
    menu.example_name = MagicMock()
    menu.new_filename = "New Design"
    menu.ui = MagicMock()
    menu._reset_example_dir()

    manager.gui_properties.winding.layers_definition = layers
    manager.gui_properties.winding.conductor_type = conductor_type
    manager.gui_properties.winding.conductor_material = "Copper"
    manager._update_frontend_properties()
    expected = manager.database_manager.materials_database["winding"]["Copper"]
    assert manager.create_backend_data()["materials"]["Copper"] == expected


def test_new_layers_use_side_dimensions_without_per_layer_copies():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.gui_properties = GUIProperties()
    menu.bobbin_board_thickness = QLineEdit("0.5")
    menu.winding_tree_widget = QTreeWidget()
    menu.winding_tree_widget.setColumnCount(6)
    menu.connections_tree_widget = QTreeWidget()
    menu.cond_type = QComboBox()
    menu.cond_type.addItems(["Rectangular", "Circular", "Litz", "Litz Rectangular"])
    menu.cond_type.setCurrentText("Litz")
    menu.conductor_segments = QLineEdit("8")
    menu._turn_number = 15
    menu._insulation_thickness = 0.05
    menu._conductor_diameter = 1.0
    menu._segments_number = 8
    menu._commit_connection_to_UserData = MagicMock()
    menu.update_connections_def = MagicMock()
    menu._display_connection_scheme = MagicMock()
    side = QTreeWidgetItem(["Side1"])
    side.setData(
        0,
        Qt.UserRole,
        {
            "type": "Winding",
            "side": 1,
            "conductor": {"width": 0.4, "height": 0.1, "diameter": 1.5},
            "strand_diameter": 0.2,
            "strand_number": 20,
        },
    )
    menu.winding_tree_widget.addTopLevelItem(side)
    menu.winding_tree_widget.setCurrentItem(side)
    menu._add_layer()
    assert side.child(0).text(4) == "--"
    assert side.child(0).data(4, Qt.UserRole) is True
    menu._add_layer()
    assert side.child(0).text(4) == "0.0"
    assert side.child(1).text(4) == "--"
    layers = menu._update_layers_definition()
    assert len(layers) == 2
    assert all(layer["conductor_diameter"] == 1.5 and layer["strand_number"] == 20 for layer in layers.values())
    assert all("conductor" not in side.child(index).data(0, Qt.UserRole) for index in range(2))
    assert app is not None


def test_litz_winding_table_preserves_side_settings():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.gui_properties = GUIProperties()
    menu.gui_properties.winding.layer_type = "Wound"
    menu.cond_type = QComboBox()
    menu.cond_type.addItems(["Rectangular", "Circular", "Litz", "Litz Rectangular"])
    menu.cond_type.setCurrentText("Litz")
    menu.build_combo = QComboBox()
    menu.build_combo.addItem("Wound")
    menu.winding_tree_widget = QTreeWidget()
    menu.winding_tree_widget.setColumnCount(6)
    menu.winding_tree_widget.setItemDelegate(WindingTreeDelegate(menu.winding_tree_widget))
    menu.conductor_segments = QLineEdit("8")
    menu.side_load_label = QLabel("Load (ohm)")
    menu.side_load = QLineEdit()
    menu.conductor_dimension_label = QLabel()
    menu.conductor_dimension = QLineEdit()
    menu.conductor_height = QLineEdit()
    menu.strand_diameter_label = QLabel()
    menu.strand_diameter = QLineEdit()
    menu.strand_number_label = QLabel()
    menu.strand_number = QLineEdit()
    menu.cond_material = QComboBox()
    menu.cond_material.addItems(["Copper", "Aluminium"])
    menu.cond_material_label = QLabel("Conductor Material")
    menu.cond_material.currentTextChanged.connect(menu._conductor_material_changed)
    menu.strand_containers = []
    menu.ui = MagicMock()
    menu._default_side_load = 1e-6
    menu._turn_number = 15
    menu._conductor_diameter = 1.0
    menu._conductor_width = 0.4
    menu._conductor_height = 0.1
    menu._insulation_thickness = 0.05
    menu._segments_number = 8
    layers = {
        "layer_1": {
            "conductor_diameter": 1.0,
            "strand_diameter": 0.1,
            "strand_number": 10,
            "conductor_material": "Copper",
            "spacing_after": 0.15,
        },
        "layer_2": {
            "conductor_diameter": 1.2,
            "strand_diameter": 0.1,
            "strand_number": 10,
            "conductor_material": "Copper",
            "spacing_after": 0.3,
        },
        "layer_3": {
            "conductor_diameter": 1.5,
            "strand_diameter": 0.2,
            "strand_number": 20,
            "conductor_material": "Aluminium",
            "spacing_after": 0.45,
        },
    }
    menu._populate_layers_from_definition(layers, {"1": ["1", "2"], "2": ["3"]}, [1.0, 2.0])
    menu._conductor_type_changed()
    first_side = menu.winding_tree_widget.topLevelItem(0)
    second_side = menu.winding_tree_widget.topLevelItem(1)
    menu.winding_tree_widget.setCurrentItem(first_side)
    menu._show_conductor_dimensions()
    assert menu._update_layers_definition()["layer_2"]["conductor_diameter"] == 1.0
    assert menu.cond_material_label.text() == "Conductor Material"
    assert menu.cond_material.currentText() == "Copper"
    menu.cond_material.setCurrentText("Aluminium")
    assert menu._update_layers_definition()["layer_1"]["conductor_material"] == "Aluminium"
    assert menu._update_layers_definition()["layer_2"]["conductor_material"] == "Aluminium"
    menu.winding_tree_widget.setCurrentItem(second_side)
    menu._show_conductor_dimensions()
    menu.cond_material.setCurrentText("Copper")
    output = menu._update_layers_definition()
    assert output["layer_1"]["conductor_material"] == output["layer_2"]["conductor_material"] == "Aluminium"
    assert output["layer_3"]["conductor_material"] == "Copper"
    menu.cond_material.setCurrentText("Aluminium")
    assert [first_side.child(0).text(4), first_side.child(1).text(4), second_side.child(0).text(4)] == [
        "0.15",
        "0.3",
        "--",
    ]
    index = menu.winding_tree_widget.indexFromItem(first_side.child(0), 4)
    editor = menu.winding_tree_widget.itemDelegate().createEditor(menu.winding_tree_widget, None, index)
    assert editor.validator().bottom() == 0.0
    final_index = menu.winding_tree_widget.indexFromItem(second_side.child(0), 4)
    assert menu.winding_tree_widget.itemDelegate().createEditor(menu.winding_tree_widget, None, final_index) is None
    assert menu._update_layers_definition()["layer_2"]["conductor_diameter"] == 1.0
    assert menu._update_layers_definition()["layer_1"]["spacing_after"] == pytest.approx(0.15)
    assert menu._update_layers_definition()["layer_3"]["spacing_after"] == pytest.approx(0.45)
    first_side.child(0).setText(4, "0.2")
    menu._winding_item_changed(first_side.child(0), 4)
    assert menu._update_layers_definition()["layer_1"]["spacing_after"] == pytest.approx(0.2)
    menu.winding_tree_widget.setCurrentItem(first_side.child(0))
    menu._show_conductor_dimensions()
    assert menu.side_load_label.text() == "Load (ohm)"
    assert menu.side_load.text() == "1.0"
    menu.side_load.setText("3.5")
    menu._side_load_changed()
    assert menu.gui_properties.winding.side_loads == [3.5, 2.0]
    menu.side_load.setText("invalid")
    menu._side_load_changed()
    assert menu.side_load.text() == "3.5"
    menu.ui.update_logger.assert_any_call("Side load must be a finite number.")
    assert menu.conductor_dimension.text() == "1.0"
    assert menu.strand_diameter.text() == "0.1"
    assert menu.strand_number.text() == "10"
    menu.strand_diameter.setText("0.12")
    menu.strand_number.setText("15")
    menu._strand_settings_changed()
    menu.conductor_dimension.setText("1.3")
    menu._conductor_dimensions_changed()
    output = menu._update_layers_definition()
    assert output["layer_1"]["conductor_diameter"] == output["layer_2"]["conductor_diameter"] == 1.3
    assert output["layer_3"]["conductor_diameter"] == 1.5
    menu.conductor_dimension.setText("")
    menu._conductor_dimensions_changed()
    assert menu.conductor_dimension.text() == "1.3"
    menu.ui.update_logger.assert_any_call("Conductor dimensions must be positive numbers.")
    menu.winding_tree_widget.setCurrentItem(second_side)
    menu._show_conductor_dimensions()
    assert menu.cond_material_label.text() == "Conductor Material"
    assert menu.cond_material.currentText() == "Aluminium"
    assert menu.conductor_dimension.text() == "1.5"
    assert menu.side_load_label.text() == "Load (ohm)"
    assert menu.side_load.text() == "2.0"
    menu.side_load.setText("4e-3")
    menu._side_load_changed()
    assert menu.gui_properties.winding.side_loads == [3.5, 0.004]
    assert menu.strand_diameter.text() == "0.2"
    assert menu.strand_number.text() == "20"
    menu.ui.update_logger.assert_any_call("Side 1: using conductor dimensions from its first layer.")
    output = menu._update_layers_definition()
    assert output["layer_1"]["strand_number"] == output["layer_2"]["strand_number"] == 15
    assert output["layer_1"]["strand_diameter"] == output["layer_2"]["strand_diameter"] == 0.12
    assert output["layer_3"]["strand_number"] == 20
    assert output["layer_3"]["conductor_diameter"] == 1.5
    assert first_side.data(0, Qt.UserRole)["strand_number"] == 15
    menu.strand_number.setText("1")
    menu._strand_settings_changed()
    assert menu.strand_number.text() == "20"
    menu.cond_type.setCurrentText("Rectangular")
    menu._conductor_type_changed()
    menu.winding_tree_widget.setCurrentItem(first_side)
    menu._show_conductor_dimensions()
    menu.conductor_dimension.setText("0.8")
    menu.conductor_height.setText("0.6")
    menu._conductor_dimensions_changed()
    rectangular = menu._update_layers_definition()
    assert rectangular["layer_1"]["conductor_width"] == rectangular["layer_2"]["conductor_width"] == 0.8
    assert rectangular["layer_1"]["conductor_height"] == rectangular["layer_2"]["conductor_height"] == 0.6
    assert rectangular["layer_3"]["conductor_width"] == 0.4
    menu.cond_type.setCurrentText("Litz Rectangular")
    menu._conductor_type_changed()
    rectangular_litz = menu._update_layers_definition()
    assert rectangular_litz["layer_1"]["conductor_width"] == 0.8
    assert rectangular_litz["layer_1"]["conductor_height"] == 0.6
    assert rectangular_litz["layer_1"]["strand_diameter"] == 0.12
    assert rectangular_litz["layer_1"]["strand_number"] == 15
    menu.cond_type.setCurrentText("Litz")
    menu._conductor_type_changed()
    assert menu._update_layers_definition()["layer_1"]["strand_number"] == 15
    assert menu._update_layers_definition()["layer_1"]["conductor_diameter"] == 1.3
    assert app is not None


def test_solid_material_is_preserved_when_switching_to_litz(monkeypatch):
    app = QApplication.instance() or QApplication([])
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    monkeypatch.setattr(main_menu, "data_manager", manager)
    monkeypatch.setattr(main_menu, "gui_properties", manager.gui_properties)
    monkeypatch.setattr(main_menu, "fe_properties", manager.properties)
    pages = QStackedWidget()
    columns = QStackedWidget()
    ui = MagicMock()
    ui.load_pages.pages = pages
    ui.left_column.menus.menus = columns

    def add_page(page_type):
        widget = QWidget()
        page_type().setupUi(widget)
        return pages.addWidget(widget)

    ui.add_page.side_effect = add_page
    window = MagicMock()
    window.ui = ui
    menu = GeometryMenu(window)
    menu.cond_material.setCurrentText("Aluminium")
    menu.cond_type.setCurrentText(CONDUCTOR_LABELS["Litz"])
    assert menu.cond_material.currentText() == "Aluminium"
    assert all(
        menu.winding_tree_widget.topLevelItem(i).data(0, Qt.UserRole)["conductor_material"] == "Aluminium"
        for i in range(menu.winding_tree_widget.topLevelItemCount())
    )
    pages.close()
    columns.close()
    assert app is not None


def test_last_spacing_marker_tracks_layer_and_side_changes():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.gui_properties = GUIProperties()
    menu.bobbin_board_thickness = QLineEdit("0.5")
    menu.gui_properties.winding.layer_type = "Wound"
    menu.winding_tree_widget = QTreeWidget()
    menu.winding_tree_widget.setColumnCount(6)
    menu.winding_tree_widget.setItemDelegate(WindingTreeDelegate(menu.winding_tree_widget))
    menu.connections_tree_widget = QTreeWidget()
    menu.cond_type = QComboBox()
    menu.cond_type.addItem("Circular")
    menu.conductor_segments = QLineEdit("8")
    menu.connection_label = QLabel()
    menu._default_side_load = 1e-6
    menu._turn_number = 1
    menu._conductor_diameter = 1.0
    menu._conductor_width = 0.4
    menu._conductor_height = 0.1
    menu._insulation_thickness = 0.05
    menu._segments_number = 8
    menu.ui = MagicMock()
    menu._commit_connection_to_UserData = MagicMock()
    menu.update_connections_def = MagicMock()
    menu._display_connection_scheme = MagicMock()
    definitions = {
        "layer_1": {"conductor_diameter": 1.0, "spacing_after": 0.1},
        "layer_2": {"conductor_diameter": 1.0, "spacing_after": 0.2},
    }
    menu._populate_layers_from_definition(definitions, {"1": ["1"], "2": ["2"]})
    first = menu.winding_tree_widget.topLevelItem(0)
    second = menu.winding_tree_widget.topLevelItem(1)
    assert first.child(0).text(4) == "0.1"
    assert second.child(0).text(4) == "--"

    menu.winding_tree_widget.setCurrentItem(first.child(0))
    menu._add_layer()
    assert first.child(1).text(0) == "Layer 3"
    assert first.child(1).text(4) == "--"
    assert second.child(0).text(4) == "0.2"
    order = menu._update_layers_definition()
    assert list(order) == ["layer_1", "layer_3", "layer_2"]

    menu.winding_tree_widget.setCurrentItem(second.child(0))
    menu._delete_layer()
    assert first.child(1).text(4) == "--"
    assert first.child(1).data(0, Qt.UserRole)["spacing_after"] == 0.0
    menu.winding_tree_widget.setCurrentItem(second)
    menu._add_layer()
    assert first.child(1).text(4) == "0.0"
    assert second.child(0).text(4) == "--"
    menu.winding_tree_widget.setCurrentItem(second)
    menu._delete_side()
    assert first.child(1).text(4) == "--"
    menu.winding_tree_widget.setCurrentItem(first.child(1))
    menu._delete_layer()
    assert first.child(0).text(4) == "--"
    assert first.child(0).data(0, Qt.UserRole)["spacing_after"] == 0.1
    assert app is not None


def test_conductor_dimensions_controls_exist_in_main_page():
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    page = Ui_Geometry()
    page.setupUi(widget)
    assert widget.findChild(QLineEdit, "conductor_dimension") is not None
    assert widget.findChild(QLineEdit, "side_load") is not None
    assert widget.findChild(QLineEdit, "conductor_height") is not None
    assert widget.findChild(QLineEdit, "strand_diameter") is not None
    assert widget.findChild(QLineEdit, "strand_number") is not None
    assert widget.findChild(QLineEdit, "layer_spacing") is None
    assert app is not None


def test_excitation_selector_displays_options():
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    page = Ui_Geometry()
    page.setupUi(widget)
    page.excitation_combo.addItems(["Voltage", "Current"])
    widget.resize(1400, 900)
    widget.show()
    app.processEvents()
    if app.platformName() != "windows":
        assert page.excitation_combo.minimumWidth() == 90
        widget.close()
        return
    combo = page.excitation_combo
    option = QStyleOptionComboBox()
    option.initFrom(combo)
    option.rect = combo.rect()
    text_area = combo.style().subControlRect(QStyle.CC_ComboBox, option, QStyle.SC_ComboBoxEditField, combo)
    assert all(combo.fontMetrics().horizontalAdvance(combo.itemText(i)) <= text_area.width() - 8 for i in range(2))
    for label in (page.label_4, page.label_12, page.excitation_label):
        assert label.fontMetrics().horizontalAdvance(label.text()) <= label.width()
    widget.close()


def test_winding_table_spacing_column_is_visible_and_explained():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.winding_tree_widget = QTreeWidget()
    menu.build_combo = QComboBox()
    menu.build_combo.addItem("Wound")
    menu._conductor_type_changed = MagicMock()

    menu._populate_winding_tree()

    header = menu.winding_tree_widget.headerItem()
    assert header.text(3) == "Insulation\n(mm)"
    assert header.text(4) == "Layer\nSpacing (mm)"
    assert header.toolTip(4) == "Gap after this layer; ignored for the final layer."
    assert menu.winding_tree_widget.isColumnHidden(2)
    assert menu.winding_tree_widget.isColumnHidden(5)
    assert header.text(6) == "Dielectric\nThickness (mm)"
    assert menu.winding_tree_widget.isColumnHidden(6)
    header_widget = menu.winding_tree_widget.header()
    assert [
        header_widget.logicalIndex(i)
        for i in range(header_widget.count())
        if not menu.winding_tree_widget.isColumnHidden(header_widget.logicalIndex(i))
    ] == [0, 1, 4, 3]
    menu.winding_tree_widget.setColumnHidden(6, False)
    assert [
        header_widget.logicalIndex(i)
        for i in range(header_widget.count())
        if not menu.winding_tree_widget.isColumnHidden(header_widget.logicalIndex(i))
    ] == [0, 1, 4, 3, 6]
    assert (
        menu.winding_tree_widget.columnWidth(0) == 120 - (header_widget.fontMetrics().horizontalAdvance("0") + 1) // 2
    )
    assert app is not None


def test_winding_table_fits_with_vertical_scrollbar():
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    page = Ui_Geometry()
    page.setupUi(widget)
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.winding_tree_widget = page.winding_tree_widget
    menu.build_combo = page.build_combo
    menu._conductor_type_changed = MagicMock()
    menu._populate_winding_tree()
    tree = page.winding_tree_widget
    side = QTreeWidgetItem(tree, ["Side1"])
    for index in range(20):
        QTreeWidgetItem(side, [f"Layer {index + 1}", "15", "", "0.05", "0.1", "", "0.1"])
    side.setExpanded(True)
    widget.resize(1400, 900)
    widget.show()
    for planar in (False, True):
        tree.setColumnHidden(6, not planar)
        tree.headerItem().setText(3, "Turn\nSpacing (mm)" if planar else "Insulation\n(mm)")
        app.processEvents()
        assert tree.verticalScrollBar().maximum() > 0
        assert tree.horizontalScrollBar().maximum() == 0
        if app.platformName() == "windows":
            for column in (3, 4, 6) if planar else (3, 4):
                text = tree.headerItem().text(column)
                assert max(tree.header().fontMetrics().horizontalAdvance(line) for line in text.splitlines()) <= (
                    tree.columnWidth(column) - 8
                )
    widget.close()


@pytest.mark.parametrize("conductor_type", ["Rectangular", "Litz Rectangular"])
def test_planar_board_thickness_open_edit_save_and_reopen(conductor_type, tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    monkeypatch.setattr(main_menu, "data_manager", manager)
    monkeypatch.setattr(main_menu, "gui_properties", manager.gui_properties)
    monkeypatch.setattr(main_menu, "fe_properties", manager.properties)
    pages, columns = QStackedWidget(), QStackedWidget()
    ui = MagicMock()
    ui.load_pages.pages = pages
    ui.left_column.menus.menus = columns

    def add_page(page_type):
        widget = QWidget()
        page_type().setupUi(widget)
        return pages.addWidget(widget)

    ui.add_page.side_effect = add_page
    window = MagicMock()
    window.ui = ui
    menu = GeometryMenu(window)
    source = Path(__file__).parents[1] / "backend" / "json_files" / "EI_planar_rectangular.json"
    data = json.loads(source.read_text())
    layers = data["winding"]["layers"]
    first = layers["layer_1"]
    first["conductor"]["type"] = conductor_type
    if conductor_type == "Litz Rectangular":
        first["conductor"].update(strand_diameter=0.01, strand_number=2)
    first["board_thickness"] = 0.3
    layers.clear()
    layers["layer_1"] = first
    layers["layer_2"] = copy.deepcopy(first)
    layers["layer_2"]["board_thickness"] = 0.7
    layers["layer_3"] = copy.deepcopy(first)
    layers["layer_3"].pop("board_thickness")
    data["bobbin"]["board_thickness"] = 0.5
    data["bobbin"]["material"] = "Custom dielectric"
    data["materials"]["Custom dielectric"] = {"epsr": 3}
    monkeypatch.setitem(manager.database_manager.materials_database["bobbin"], "Custom dielectric", {"epsr": 3})
    data["circuit"]["connections"] = {"1": {"S1": {"1": "Layer", "2": "Layer", "3": "Layer"}}}
    data["circuit"]["side_loads"] = [1e-6]
    source = tmp_path / "planar.json"
    source.write_text(json.dumps(data))
    target = tmp_path / "saved.json"
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda **kwargs: (str(source), ""))
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda **kwargs: (str(target), ""))

    menu.example_button_clicked()
    tree = menu.winding_tree_widget
    side = tree.topLevelItem(0)
    assert not tree.isColumnHidden(6)
    assert menu.bobbin_groupbox.findChild(QComboBox, "insulation_material_combo") is None
    turn_spacing_width = tree.columnWidth(3)
    assert menu.bobbin_label.isHidden()
    assert menu.bobbin_board_thickness.isHidden()
    assert not menu.top_margin.isHidden()
    assert not menu.side_margin.isHidden()
    assert menu.bobbin_groupbox.title() == "Margin"
    assert menu.bobbin_checkbox.text() == "Include Insulation"
    assert tree.isColumnHidden(4)
    assert tree.headerItem().text(3) == "Turn\nSpacing (mm)"
    assert tree.headerItem().text(6) == "Dielectric\nThickness (mm)"
    assert tree.headerItem().toolTip(6) == "Dielectric thickness beneath this layer."
    assert [side.child(i).text(6) for i in range(3)] == ["0.3", "0.7", "0.5"]
    index = tree.indexFromItem(side.child(0), 6)
    editor = tree.itemDelegate().createEditor(tree, None, index)
    assert editor.validator().bottom() == 0.0
    side.child(0).setText(6, "0.9")
    side.child(1).setText(6, "0")
    menu.build_combo.setCurrentText("Wound")
    assert tree.isColumnHidden(6)
    assert menu.bobbin_groupbox.findChild(QComboBox, "insulation_material_combo") is None
    assert tree.columnWidth(3) == turn_spacing_width
    assert not menu.bobbin_label.isHidden()
    assert not menu.bobbin_board_thickness.isHidden()
    assert menu.bobbin_groupbox.title() == "Margin and Bobbin"
    pages.resize(1400, 900)
    pages.show()
    app.processEvents()
    margin_positions = (menu.top_margin.pos(), menu.side_margin.pos())
    assert menu.top_margin.y() < menu.side_margin.y() < menu.bobbin_board_thickness.y()
    menu.build_combo.setCurrentText("Planar")
    app.processEvents()
    assert (menu.top_margin.pos(), menu.side_margin.pos()) == margin_positions
    assert not tree.isColumnHidden(6)
    assert side.child(0).text(6) == "0.9"
    menu.bobbin_board_thickness.setText("")
    tree.setCurrentItem(side)
    menu._add_layer()
    assert side.childCount() == 4
    assert side.child(3).text(6) == "0.1"
    assert side.child(2).text(6) == "0.5"

    menu.save_button_clicked()
    saved = json.loads(target.read_text())
    Validation().validate_json(saved)
    assert [saved["winding"]["layers"][f"layer_{i}"]["insulation_thickness"] for i in range(1, 5)] == [
        0.9,
        0.0,
        0.5,
        0.1,
    ]
    assert saved["bobbin"]["board_thickness"] == 0.5
    assert saved["bobbin"]["material"] == "Custom dielectric"
    assert saved["materials"]["Custom dielectric"]["epsr"] == 3
    assert all("spacing_after" not in layer for layer in saved["winding"]["layers"].values())
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda **kwargs: (str(target), ""))
    menu.example_button_clicked()
    side = tree.topLevelItem(0)
    assert [side.child(i).text(6) for i in range(4)] == ["0.9", "0.0", "0.5", "0.1"]
    assert manager.gui_properties.bobbin_board_and_margin.material == "Custom dielectric"
    pages.close()
    columns.close()
    assert app is not None


def test_ep_planar_insulation_displays_and_saves_without_float_artifacts(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication([])
    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    monkeypatch.setattr(main_menu, "data_manager", manager)
    monkeypatch.setattr(main_menu, "gui_properties", manager.gui_properties)
    monkeypatch.setattr(main_menu, "fe_properties", manager.properties)
    pages, columns = QStackedWidget(), QStackedWidget()
    ui = MagicMock()
    ui.load_pages.pages = pages
    ui.left_column.menus.menus = columns

    def add_page(page_type):
        widget = QWidget()
        page_type().setupUi(widget)
        return pages.addWidget(widget)

    ui.add_page.side_effect = add_page
    window = MagicMock()
    window.ui = ui
    menu = GeometryMenu(window)
    source = Path(__file__).parents[1] / "backend" / "json_files" / "EP_planar_rectangular.json"
    data = json.loads(source.read_text(encoding="utf-8"))
    data["winding"]["layer_spacing"] = 0.1
    source = tmp_path / "legacy_ep_with_gap.json"
    source.write_text(json.dumps(data), encoding="utf-8")
    menu._load_etk_json(source)
    tree = menu.winding_tree_widget
    items = {
        int(side.child(index).data(0, Qt.UserRole)["id"]): side.child(index)
        for side in (tree.topLevelItem(i) for i in range(tree.topLevelItemCount()))
        for index in range(side.childCount())
    }
    assert {number: item.text(6) for number, item in items.items()} == {
        number: "0.2" if number == 1 else "0.3" for number in range(1, 9)
    }
    items[3].setText(6, "0.123456789012345")
    target = tmp_path / "saved.json"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda **kwargs: (str(target), ""))
    menu.save_button_clicked()
    saved = json.loads(target.read_text(encoding="utf-8"))
    assert saved["winding"]["layers"]["layer_2"]["insulation_thickness"] == 0.3
    assert saved["winding"]["layers"]["layer_3"]["insulation_thickness"] == 0.123456789012345
    pages.close()
    columns.close()
    assert app is not None


@pytest.mark.parametrize("shape", ["rectangular", "circular"])
@pytest.mark.parametrize("draw_insulation", [False, True])
def test_planar_board_and_conductor_geometry_use_each_layers_thickness(shape, draw_insulation):
    from ansys.aedt.toolkits.electronic_transformer.backend.workflows.geometry_common import CoreCrossSection

    conductor = Conductor(type="Rectangular", width=1.0, height=0.5)
    layers = {
        f"layer_{i}": Layer(conductor=conductor, insulation_thickness=thickness, turns={"quantity": 1})
        for i, thickness in ((3, 0.9), (1, 0.2), (2, 0.1))
    }
    app = MagicMock()
    core = Core(type="E", dimensions={"D_1": 12.0, "D_2": 10.0, "D_3": 3.0, "D_5": 10.0, "D_6": 3.0})
    properties = WindingProperties(layer_type="Planar", layers=layers)
    bobbin = Bobbin(draw_bobbin=draw_insulation, board_thickness=1.5)
    boards = BobbinGeometry("Boards", app, bobbin, core, properties, Settings())
    winding = Winding("Windings", app, properties, core, Settings(), bobbin)
    winding.core_cross_section = CoreCrossSection.rectangular if shape == "rectangular" else CoreCrossSection.circular
    winding._Winding__create_single_turn = MagicMock()
    winding._Winding__create_winding()
    positions = [call.args[2] for call in winding._Winding__create_single_turn.call_args_list]
    if not draw_insulation:
        boards.create_geometry()
        app.modeler.create_box.assert_not_called()
        app.modeler.create_cylinder.assert_not_called()
    elif shape == "rectangular":
        boards._Bobbin__draw_board_rectangular(20, 10, 3, 10, 3, 0, 1.5, layers)
        calls = app.modeler.create_box.call_args_list
        board_calls = [call for call in calls if call.kwargs["name"].startswith("Board_layer")]
        heights = [call.kwargs["sizes"][2] for call in board_calls]
    else:
        boards._Bobbin__draw_board_circular(20, 10, 3, 10, 0, 1.5, layers)
        calls = app.modeler.create_cylinder.call_args_list
        board_calls = [call for call in calls if call.kwargs["name"].startswith("Board_layer")]
        heights = [call.kwargs["height"] for call in board_calls]
    if draw_insulation:
        assert heights == pytest.approx([0.2, 0.1, 0.9])
        assert [call.kwargs["origin"][2] + height for call, height in zip(board_calls, heights)] == pytest.approx(
            positions
        )
    assert positions[1] - positions[0] == pytest.approx(0.6)
    assert positions[2] - positions[1] == pytest.approx(1.4)


def test_planar_fit_counts_every_board_thickness():
    layers = {
        f"layer_{i}": Layer(
            conductor=Conductor(type="Rectangular", width=1, height=1), board_thickness=thickness, turns={"quantity": 1}
        )
        for i, thickness in enumerate((0.2, 0.0, 0.8), 1)
    }
    winding = WindingProperties(layer_type="Planar", layers=layers)
    core = Core(type="E", dimensions={"D_2": 10.0, "D_3": 0.0, "D_5": 2.0})
    validate = Validation()._Validation__validate_winding
    assert validate(core, winding, Bobbin(board_thickness=9)) == []
    core.dimensions["D_5"] = 1.99
    assert "Cannot accommodate all windings, increase D_5" in validate(core, winding, Bobbin(board_thickness=9))


def test_planar_board_thickness_json_validation_and_backend_fallback(tmp_path):
    from ansys.aedt.toolkits.electronic_transformer.backend.api import ToolkitBackend

    source = Path(__file__).parents[1] / "backend" / "json_files" / "EI_planar_rectangular.json"
    data = json.loads(source.read_text())
    data["json_version"] = "0.2.0"
    data["bobbin"]["board_thickness"] = 0.6
    data["winding"]["layers"]["layer_1"]["board_thickness"] = 0.2
    data["winding"]["layers"]["layer_2"]["board_thickness"] = 0.0
    Validation().validate_json(data)
    invalid = copy.deepcopy(data)
    invalid["winding"]["layers"]["layer_1"]["board_thickness"] = -0.1
    with pytest.raises(Exception, match="Invalid input data"):
        Validation().validate_json(invalid)
    source = tmp_path / "legacy.json"
    source.write_text(json.dumps(data))
    backend = ToolkitBackend()
    backend.load_properties_from_json(source)
    assert backend.properties.winding.layers["layer_1"].insulation_thickness == pytest.approx(0.2)
    assert backend.properties.winding.layers["layer_2"].insulation_thickness == 0
    assert backend.properties.winding.layers["layer_3"].insulation_thickness == pytest.approx(0.6)


@pytest.mark.parametrize(
    ("layer_type", "conductor_type"),
    [
        ("Wound", "Circular"),
        ("Wound", "Rectangular"),
        ("Wound", "Litz"),
        ("Wound", "Litz Rectangular"),
        ("Planar", "Rectangular"),
        ("Planar", "Litz Rectangular"),
    ],
)
def test_layer_properties_frontend_to_backend_round_trip(tmp_path, layer_type, conductor_type):
    from ansys.aedt.toolkits.electronic_transformer.backend.api import ToolkitBackend

    filename = "EI_planar_rectangular.json" if layer_type == "Planar" else "RM_wound_circular.json"
    source = Path(__file__).parents[1] / "backend" / "json_files" / filename
    data = json.loads(source.read_text())
    layer = data["winding"]["layers"]["layer_1"]
    layer["conductor"]["type"] = conductor_type
    if conductor_type in ("Rectangular", "Litz Rectangular"):
        layer["conductor"].pop("diameter", None)
        layer["conductor"].update(width=2.0, height=1.0)
    else:
        layer["conductor"].update(diameter=2.0)
    if conductor_type in ("Litz", "Litz Rectangular"):
        layer["conductor"].update(strand_diameter=0.1, strand_number=10)
    layer["spacing_after"] = 0.0
    if layer_type == "Planar":
        layer["board_thickness"] = 0.0
    second_layer = copy.deepcopy(layer)
    second_layer["spacing_after"] = 0.35
    if layer_type == "Planar":
        second_layer["board_thickness"] = 0.25
    data["winding"]["layers"] = {"layer_1": layer, "layer_2": second_layer}
    data["circuit"]["connections"] = {"1": {"S1": {"1": "Layer", "2": "Layer"}}}
    data["circuit"]["side_loads"] = [1e-6]
    source = tmp_path / "input.json"
    source.write_text(json.dumps(data), encoding="utf-8")

    manager = DataManager()
    manager.gui_properties = GUIProperties()
    manager.properties = Properties()
    message, valid = manager._import_data_from_json(source)
    assert valid, message
    manager._update_frontend_properties()
    output = manager.create_backend_data()
    assert output["json_version"] == "0.4.0"
    Validation().validate_json(output)
    target = tmp_path / "saved.json"
    target.write_text(json.dumps(output), encoding="utf-8")
    backend = ToolkitBackend()
    backend.load_properties_from_json(target)
    layers = backend.properties.winding.layers
    assert all(layer.conductor.type == conductor_type for layer in layers.values())
    if layer_type == "Planar":
        assert [layers[f"layer_{i}"].insulation_thickness for i in (1, 2)] == pytest.approx([0.0, 0.25])
    else:
        assert [layers[f"layer_{i}"].spacing_after for i in (1, 2)] == pytest.approx([0.0, 0.35])


def test_planar_zero_thickness_creates_no_board_geometry():
    app = MagicMock()
    layers = {"layer_1": Layer(board_thickness=0)}
    board = BobbinGeometry(
        "Boards",
        app,
        Bobbin(draw_bobbin=True, board_thickness=1),
        Core(type="E"),
        WindingProperties(layer_type="Planar", layers=layers),
        Settings(),
    )
    board.create_geometry()
    app.modeler.create_box.assert_not_called()
    app.modeler.create_cylinder.assert_not_called()
    assert board.objects_list == []


@pytest.mark.parametrize(
    "layer_type,conductor_type",
    [("Wound", "Rectangular"), ("Wound", "Circular"), ("Planar", "Rectangular")],
)
def test_winding_fit_counts_spacing_between_layers_only(layer_type, conductor_type):
    conductor = Conductor(type=conductor_type, width=1.0, diameter=1.0, height=1.0)
    layers = {
        f"layer_{index}": Layer(conductor=conductor, spacing_after=spacing, turns={"quantity": 1})
        for index, spacing in enumerate((0.2, 0.4, 100.0), start=1)
    }
    winding = WindingProperties(layer_type=layer_type, layers=layers)
    core = Core(type="E", dimensions={"D_2": 7.2, "D_3": 0.0, "D_5": 1.8})
    validate = Validation()._Validation__validate_winding

    assert validate(core, winding, Bobbin()) == []
    if layer_type == "Wound":
        core.dimensions["D_2"] = 7.1
        expected = "Cannot accommodate all windings, increase D_2"
    else:
        core.dimensions["D_5"] = 1.75
        expected = "Cannot accommodate all windings, increase D_5"
    assert expected in validate(core, winding, Bobbin())


@pytest.mark.parametrize("layer_type", ["Wound", "Planar"])
def test_winding_geometry_uses_backend_layer_order(layer_type):
    conductor = Conductor(type="Rectangular", width=1.0, height=1.0)
    layers = {
        name: Layer(conductor=conductor, spacing_after=spacing, turns={"quantity": 1})
        for name, spacing in (("layer_1", 0.2), ("layer_3", 0.4), ("layer_2", 100.0))
    }
    core = Core(type="E", dimensions={"D_2": 10.0, "D_3": 3.0, "D_5": 10.0, "D_6": 3.0})
    winding = Winding(
        "Windings", MagicMock(), WindingProperties(layer_type=layer_type, layers=layers), core, Settings(), Bobbin()
    )
    winding._Winding__create_single_turn = MagicMock(return_value=["wire"])
    winding._Winding__create_winding()
    calls = winding._Winding__create_single_turn.call_args_list
    assert [call.args[3] for call in calls] == [1, 2, 3]
    if layer_type == "Wound":
        assert [call.args[0] for call in calls] == pytest.approx([4.0, 6.4, 208.4])
    else:
        assert [call.args[2] for call in calls] == pytest.approx([-5.0, -3.8, 97.2])


def test_conductor_type_switch_keeps_winding_layout_stable():
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    page = Ui_Geometry()
    page.setupUi(widget)
    menu = GeometryMenu.__new__(GeometryMenu)
    for name in (
        "winding_tree_widget",
        "cond_type",
        "conductor_dimension_label",
        "conductor_dimension",
        "conductor_height",
        "strand_diameter_label",
        "strand_diameter",
        "strand_number_label",
        "strand_number",
        "side_load_label",
        "side_load",
        "cond_material",
    ):
        setattr(menu, name, getattr(page, name))
    menu.cond_material_label = page.conductor_material_label
    widget.resize(1400, 900)
    widget.show()
    geometries = []
    strand_geometries = {}
    menu.geometry_menu_widget = widget
    menu.strand_containers = [
        page.height_row_placeholder,
        page.strand_row_placeholder,
        page.height_field_container,
        page.strand_count_field_container,
    ]
    for container in menu.strand_containers:
        policy = container.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        container.setSizePolicy(policy)
    assert [page.cond_type.itemText(i) for i in range(page.cond_type.count())] == list(CONDUCTOR_LABELS.values())
    for conductor_type in ("Rectangular", "Circular", "Litz", "Litz Rectangular", "Litz", "Rectangular"):
        page.cond_type.setCurrentText(CONDUCTOR_LABELS[conductor_type])
        menu._show_conductor_dimensions()
        for _ in range(3):
            app.processEvents()
        assert page.winding_tree_widget.height() == 254
        assert page.winding_tree_widget.geometry().bottom() < page.connections_tree_widget.geometry().top()
        assert page.connections_tree_widget.height() == 180
        assert page.label_10.geometry().top() == page.connections_tree_widget.geometry().top()
        assert page.label_10.geometry().bottom() < page.series.geometry().top()
        assert page.series.geometry().bottom() < page.parallel.geometry().top()
        assert page.parallel.geometry().bottom() < page.ungroup.geometry().top()
        assert page.connections_tree_widget.geometry().bottom() <= page.groupBox_2.height() - 15
        assert page.groupBox_2.geometry().bottom() < page.groupBox_5.geometry().top()
        label = page.label_7
        assert page.cond_type.x() == label.geometry().right() + 1 + page.gridLayout_5.horizontalSpacing()
        if app.platformName() == "windows":
            assert (
                page.conductor_dimension_label.fontMetrics().horizontalAdvance(page.conductor_dimension_label.text())
                <= page.conductor_dimension_label.width()
            )
            table_left = page.winding_tree_widget.mapTo(page.groupBox_2, page.winding_tree_widget.rect().topLeft()).x()
            connection_left = page.connections_tree_widget.mapTo(
                page.groupBox_2, page.connections_tree_widget.rect().topLeft()
            ).x()
            combo_left = page.build_combo.mapTo(page.groupBox_2, page.build_combo.rect().topLeft()).x()
            assert table_left == connection_left == combo_left
            label = page.conductor_material_label
            assert label.fontMetrics().horizontalAdvance(label.text()) <= label.width()
            assert page.winding_tree_widget.width() == page.connections_tree_widget.width() == 454
            assert table_left + page.winding_tree_widget.width() <= page.groupBox_2.width() - 9
        geometries.append(
            (
                conductor_type,
                tuple(
                    item.geometry().getRect()
                    for item in (
                        page.cond_type,
                        page.conductor_dimension_label,
                        page.side_load,
                        page.winding_tree_widget,
                    )
                ),
            )
        )
        assert page.build_combo.y() == page.cond_type.y()
        assert page.conductor_material_label.y() == page.conductor_dimension_label.y()
        assert page.build_combo.x() == page.cond_material.x() == page.side_load.x()
        assert page.label_6.x() == page.conductor_material_label.x() == page.side_load_label.x()
        assert page.label_7.x() == page.conductor_dimension_label.x()
        assert page.build_combo.y() < page.cond_material.y() < page.side_load.y()
        assert page.strand_diameter.isVisible() == (conductor_type in ("Litz", "Litz Rectangular"))
        assert page.conductor_height.isVisible() == (conductor_type in ("Rectangular", "Litz Rectangular"))
        if conductor_type in ("Rectangular", "Litz Rectangular"):
            assert page.conductor_dimension_label.text() == "Size (W x H) (mm)"
            width_pos = page.conductor_dimension.mapTo(widget, page.conductor_dimension.rect().topLeft())
            height_pos = page.conductor_height.mapTo(widget, page.conductor_height.rect().topLeft())
            assert width_pos.y() == height_pos.y()
            assert width_pos.x() < height_pos.x()
        if conductor_type in ("Litz", "Litz Rectangular"):
            strand_geometries[conductor_type] = tuple(
                (item.mapTo(widget, item.rect().topLeft()), item.size())
                for item in (
                    page.strand_diameter_label,
                    page.strand_diameter,
                    page.strand_number_label,
                    page.strand_number,
                )
            )
        if conductor_type == "Litz":
            assert page.conductor_dimension_label.text() == "Bundle Dia (mm)"
            assert page.strand_number.isVisible()
            dimension_pos = page.conductor_dimension.mapTo(widget, page.conductor_dimension.rect().topLeft())
            diameter_pos = page.strand_diameter.mapTo(widget, page.strand_diameter.rect().topLeft())
            count_pos = page.strand_number.mapTo(widget, page.strand_number.rect().topLeft())
            assert dimension_pos.x() == diameter_pos.x() == count_pos.x()
            assert dimension_pos.y() < diameter_pos.y() < count_pos.y()
            assert page.strand_number_label.mapTo(widget, page.strand_number_label.rect().topLeft()).x() == (
                page.strand_diameter_label.mapTo(widget, page.strand_diameter_label.rect().topLeft()).x()
            )
            assert dimension_pos.x() - page.cond_type.mapTo(widget, page.cond_type.rect().topLeft()).x() == 0
    for (litz_position, litz_size), (rectangular_position, rectangular_size) in zip(
        strand_geometries["Litz"], strand_geometries["Litz Rectangular"]
    ):
        assert abs(litz_position.x() - rectangular_position.x()) <= 2
        assert litz_position.y() == rectangular_position.y()
        assert abs(litz_size.width() - rectangular_size.width()) <= 2
        assert litz_size.height() == rectangular_size.height()
    for conductor_type, geometry in geometries:
        for name, actual, expected in zip(
            ("cond_type", "conductor_dimension_label", "side_load", "winding_tree_widget"),
            geometry,
            geometries[0][1],
            strict=True,
        ):
            x, y, width, height = actual
            expected_x, expected_y, expected_width, expected_height = expected
            message = f"{conductor_type} {name}: {actual} != {expected}"
            assert abs(x - expected_x) <= 2, message
            assert y == expected_y, message
            assert abs(width - expected_width) <= 2, message
            assert height == expected_height, message
    widget.close()


@pytest.mark.parametrize("litz", [True, False])
def test_winding_tree_aligned_at_top_of_grid_cell(litz):
    app = QApplication.instance() or QApplication([])
    widget = QWidget()
    page = Ui_Geometry()
    page.setupUi(widget)
    for field in (page.strand_diameter, page.strand_diameter_label, page.strand_number, page.strand_number_label):
        field.setVisible(litz)
    widget.resize(1400, 900)
    widget.show()
    app.processEvents()
    tree = page.winding_tree_widget
    assert tree.minimumHeight() <= tree.maximumHeight()
    assert tree.y() == page.gridLayout_5.cellRect(5, 1).top()
    preceding = page.strand_diameter if litz else page.conductor_height
    assert tree.mapTo(widget, tree.rect().topLeft()).y() >= preceding.mapTo(widget, preceding.rect().bottomLeft()).y()
    widget.close()


def test_connection_label_and_stashed_connections_follow_selected_side():
    app = QApplication.instance() or QApplication([])
    menu = GeometryMenu.__new__(GeometryMenu)
    menu.gui_properties = GUIProperties()
    menu.winding_tree_widget = QTreeWidget()
    menu.connections_tree_widget = QTreeWidget()
    menu.connection_label = QLabel()
    menu._connection_side = ""
    menu._importing_connections = False
    for number in (1, 2):
        side = QTreeWidgetItem([f"Side{number}"])
        side.setData(0, Qt.UserRole, {"side": number, "type": "Winding"})
        menu.winding_tree_widget.addTopLevelItem(side)
    side1 = menu.winding_tree_widget.topLevelItem(0)
    side2 = menu.winding_tree_widget.topLevelItem(1)
    menu.winding_tree_widget.setCurrentItem(side1)
    menu._stash_connections()
    assert menu.connection_label.text() == "Connect Side1 in:"
    menu.connections_tree_widget.addTopLevelItem(menu._connection_to_item({"type": "Layer", "id": "1"}))
    menu.winding_tree_widget.setCurrentItem(side2)
    menu._stash_connections()
    assert menu.connection_label.text() == "Connect Side2 in:"
    assert side1.data(0, Qt.UserRole)["conn_saved"]["id"] == "1"
    menu.winding_tree_widget.setCurrentItem(side1)
    menu._stash_connections()
    assert menu.connection_label.text() == "Connect Side1 in:"
    assert menu.connections_tree_widget.topLevelItem(0).data(0, Qt.UserRole)["id"] == "1"
    assert app is not None
