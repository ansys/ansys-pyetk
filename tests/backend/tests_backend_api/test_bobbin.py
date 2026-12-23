# -*- coding: utf-8 -*-
#
# Copyright (C) 2023 - 2026 ANSYS, Inc. and/or its affiliates.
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

from pathlib import Path

import pytest

json_files_path = Path(__file__).parents[1] / "json_files"
vol_limit = 1e-5

pytestmark = [pytest.mark.backend]


class TestBackendAPI:
    @pytest.mark.parametrize("filename", ["EI_planar_rectangular.json", "RM_planar_rectangular.json"])
    def test_create_planar_boards_with_individual_thicknesses(self, aedt_common_fixture_function, filename):
        aedt_common_fixture_function.load_properties_from_json(json_files_path / filename)
        layers = list(aedt_common_fixture_function.properties.winding.layers.values())
        thicknesses = [0.2, 0.0, 0.4] + [0.1] * (len(layers) - 3)
        for layer, thickness in zip(layers, thicknesses):
            layer.insulation_thickness = thickness

        bobbin = aedt_common_fixture_function.create_bobbin_geometry()
        board_names = {obj.name for obj in bobbin.objects_list}
        assert len(board_names) == sum(thickness > 0 for thickness in thicknesses)
        aedt_common_fixture_function.connect_design("Maxwell3D")
        try:
            modeler = aedt_common_fixture_function.aedtapp.modeler
            lower_positions = {}
            for index, thickness in enumerate(thicknesses, 1):
                name = f"Board_layer_{index}"
                if thickness == 0:
                    assert name not in board_names
                else:
                    bounds = modeler[name].bounding_box
                    assert bounds[5] - bounds[2] == pytest.approx(thickness, abs=1e-5)
                    lower_positions[index] = bounds[2]
            expected_distance = sum(layer.insulation_thickness + layer.conductor.height for layer in layers[:2])
            assert lower_positions[3] - lower_positions[1] == pytest.approx(expected_distance, abs=1e-5)
        finally:
            aedt_common_fixture_function.release_aedt()

    def test_create_bobbin_geometry_planar_rectangular(self, aedt_common_fixture_function):
        json_file_name = "EI_planar_rectangular.json"
        json_path = Path(json_files_path) / json_file_name
        aedt_common_fixture_function.load_properties_from_json(json_path)

        bobbin = aedt_common_fixture_function.create_bobbin_geometry()

        assert bobbin.volume > 0 and round(abs(bobbin.volume - 204.8), 4) < vol_limit

    def test_create_bobbin_geometry_planar_circular(self, aedt_common_fixture_function):
        json_file_name = "RM_planar_rectangular.json"
        json_path = Path(json_files_path) / json_file_name
        aedt_common_fixture_function.load_properties_from_json(json_path)

        bobbin = aedt_common_fixture_function.create_bobbin_geometry()

        assert bobbin.volume > 0 and round(abs(bobbin.volume - 1086.5826510971026), 4) < vol_limit

    def test_create_bobbin_geometry_wound_circular(self, aedt_common_fixture_function):
        json_file_name = "EC_wound_rectangular.json"
        json_path = Path(json_files_path) / json_file_name
        aedt_common_fixture_function.load_properties_from_json(json_path)

        bobbin = aedt_common_fixture_function.create_bobbin_geometry()

        assert bobbin.volume > 0 and round(abs(bobbin.volume - 110.30603045651762), 4) < vol_limit

    def test_create_bobbin_geometry_wound_rectangular(self, aedt_common_fixture_function):
        json_file_name = "UI_wound_rectangular.json"
        json_path = Path(json_files_path) / json_file_name
        aedt_common_fixture_function.load_properties_from_json(json_path)
        aedt_common_fixture_function.properties.bobbin.draw_bobbin = True

        bobbin = aedt_common_fixture_function.create_bobbin_geometry()

        assert bobbin.volume > 0 and round(abs(bobbin.volume - 2975.019933), 4) < vol_limit
