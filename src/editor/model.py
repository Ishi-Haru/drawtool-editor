from __future__ import annotations

import copy
from dataclasses import dataclass
from typing import Any, Dict, List

ProjectConfig = Dict[str, Any]
ElementCfg = Dict[str, Any]


@dataclass
class ElementSelection:
	layer_index: int
	element_index: int
	element: ElementCfg


@dataclass
class LayerSelection:
	index: int
	layer: Dict[str, Any]


def default_config() -> ProjectConfig:
	return {
		"version": "0.1",
		"canvas": {"width": 1280, "height": 720, "background": "#FFFFFF"},
		"assets": {"base_dir": "assets"},
		"output": {"path": "output/figure.png"},
		"layers": [
			{
				"id": "default",
				"order": 0,
				"elements": [],
			}
		],
	}


def ensure_layers(config: ProjectConfig) -> None:
	if "layers" not in config and "elements" in config:
		config["layers"] = [
			{"id": "legacy", "order": 0, "elements": config["elements"]}
		]


def normalize_config(config: ProjectConfig) -> None:
	config.setdefault("assets", {})
	config["assets"]["base_dir"] = "assets"
	config.setdefault("output", {})
	config["output"]["path"] = "output/figure.png"


def clone_element(element: ElementCfg) -> ElementCfg:
	return copy.deepcopy(element)


def layer_elements(config: ProjectConfig) -> List[ElementCfg]:
	"""Get first layer elements (legacy compatibility)."""
	return config["layers"][0]["elements"]


def get_layers(config: ProjectConfig) -> List[Dict[str, Any]]:
	"""Get all layers."""
	return config["layers"]


def get_layer_elements(config: ProjectConfig, layer_index: int) -> List[ElementCfg]:
	"""Get elements from specific layer."""
	return config["layers"][layer_index]["elements"]


def add_layer(config: ProjectConfig, layer_id: str) -> None:
	"""Add a new layer."""
	layers = config["layers"]
	max_order = max((layer.get("order", 0) for layer in layers), default=0)
	new_layer = {
		"id": layer_id,
		"order": max_order + 10,
		"elements": [],
	}
	layers.append(new_layer)


def delete_layer(config: ProjectConfig, layer_index: int) -> None:
	"""Delete a layer."""
	if len(config["layers"]) <= 1:
		raise ValueError("Cannot delete the last layer")
	config["layers"].pop(layer_index)


def move_element_to_layer(
	config: ProjectConfig,
	from_layer_idx: int,
	element_idx: int,
	to_layer_idx: int,
) -> None:
	"""Move element from one layer to another."""
	element = config["layers"][from_layer_idx]["elements"].pop(element_idx)
	config["layers"][to_layer_idx]["elements"].append(element)
