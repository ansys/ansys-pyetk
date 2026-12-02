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

"""
Test module for the external circuit schematic pages.

This module checks that, for a transformer with two or more sides, each side of the
external circuit is drawn on its own schematic page and that the exported netlist
has no shorted elements.

Destination in ansys-pyetk: ``tests/backend/tests_backend_api/test_circuit_pages.py``.
"""

from pathlib import Path
import re

from ansys.aedt.core.generic.general_methods import is_linux
import pytest

from ansys.aedt.toolkits.electronic_transformer.backend.models import properties

json_files_path = Path(__file__).parents[1] / "json_files"

pytestmark = [pytest.mark.backend]


def _shorted_netlist_lines(netlist):
    """Return the two-terminal elements whose two nets are the same."""
    shorted = []
    for line in netlist.splitlines():
        match = re.match(r"^([RLVI]\S*)\s+(\S+)\s+(\S+)\s", line)
        if match and match.group(2) == match.group(3):
            shorted.append(line.strip())
    return shorted


@pytest.mark.skipif(is_linux, reason="Crashing on Linux")
class TestCircuitPages:
    def test_01_create_model(self, aedt_common_fixture_class):
        json_path = json_files_path / "E_wound_rectangular.json"
        aedt_common_fixture_class.load_properties_from_json(json_path)

        assert len(properties.circuit.connections) >= 2
        assert aedt_common_fixture_class.create_model()

    def test_02_each_side_has_its_own_page(self, aedt_common_fixture_class):
        aedt_common_fixture_class.connect_design("Maxwell3D")
        aedtapp = aedt_common_fixture_class.aedtapp
        sides = len(properties.circuit.connections)

        circuit_design_name = next(name for name in aedtapp.design_list if "circuit" in name.lower())
        cir = aedtapp.desktop_class[[aedtapp.project_name, circuit_design_name]]

        used_pages = {comp.page for comp in cir.modeler.schematic.components.values()}
        assert cir.modeler.oeditor.GetNumPages() >= sides
        assert used_pages == set(range(1, sides + 1))

    def test_03_netlist_has_no_shorted_elements(self, aedt_common_fixture_class):
        aedt_common_fixture_class.connect_design("Maxwell3D")
        aedtapp = aedt_common_fixture_class.aedtapp

        circuit_design_name = next(name for name in aedtapp.design_list if "circuit" in name.lower())
        cir = aedtapp.desktop_class[[aedtapp.project_name, circuit_design_name]]

        netlist_file = Path(cir.project_path) / f"{circuit_design_name}.sph"
        assert netlist_file.exists()
        assert not _shorted_netlist_lines(netlist_file.read_text())
