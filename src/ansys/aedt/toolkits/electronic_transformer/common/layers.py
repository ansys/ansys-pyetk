# Copyright (C) 2023 - 2026 Synopsys, Inc. and ANSYS, Inc. All rights reserved.
# SPDX-License-Identifier: Apache-2.0
"""Layer ordering and legacy planar insulation conversion."""

from decimal import Decimal
import re


def ordered_layers(layers):
    """Return contiguous layers in physical layer-number order."""
    if not isinstance(layers, dict):
        raise ValueError("Winding layers must be an object.")

    items = list(layers.items())
    if any(not isinstance(name, str) or re.fullmatch(r"layer_[0-9]+", name) is None for name, _ in items):
        raise ValueError("Layer names must match 'layer_<number>'.")

    items.sort(key=lambda item: int(item[0].removeprefix("layer_")))
    if [name for name, _ in items] != [f"layer_{index}" for index in range(1, len(items) + 1)]:
        raise ValueError("Layer names must be contiguous, starting at 'layer_1'.")
    return items


def planar_insulation_thicknesses(layers, board_thickness, layer_spacing):
    """Convert legacy board and preceding gap values to insulation beneath each layer."""
    result = {}
    previous_spacing = 0.0
    for name, layer in ordered_layers(layers):
        if "insulation_thickness" in layer:
            result[name] = layer["insulation_thickness"]
        else:
            thickness = layer.get("board_thickness", board_thickness)
            result[name] = float(Decimal(str(thickness)) + Decimal(str(previous_spacing)))
        previous_spacing = layer.get("spacing_after", layer_spacing)
    return result
