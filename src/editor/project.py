from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .model import ProjectConfig, default_config, ensure_layers, normalize_config


@dataclass
class ProjectState:
	project_root: Path
	project_dir: Path
	assets_dir: Path
	output_dir: Path
	config: ProjectConfig
	config_path: Optional[Path]

	@classmethod
	def create(cls, project_root: Path) -> "ProjectState":
		project_dir = project_root
		state = cls(
			project_root=project_root,
			project_dir=project_dir,
			assets_dir=project_dir / "assets",
			output_dir=project_dir / "output",
			config=default_config(),
			config_path=None,
		)
		state.ensure_dirs()
		return state

	def ensure_dirs(self) -> None:
		self.assets_dir.mkdir(parents=True, exist_ok=True)
		self.output_dir.mkdir(parents=True, exist_ok=True)

	def reset(self) -> None:
		self.config = default_config()
		self.config_path = None
		self.set_project_dir(self.project_root)

	def set_project_dir(self, project_dir: Path) -> None:
		self.project_dir = project_dir
		self.assets_dir = project_dir / "assets"
		self.output_dir = project_dir / "output"
		self.ensure_dirs()

	def load_config(self, config_path: Path) -> None:
		with open(config_path, "r", encoding="utf-8") as fp:
			self.config = json.load(fp)
		ensure_layers(self.config)
		normalize_config(self.config)
		self.config_path = config_path
		self.set_project_dir(config_path.parent)

	def save_config(self, config_path: Path) -> None:
		normalize_config(self.config)
		with open(config_path, "w", encoding="utf-8") as fp:
			json.dump(self.config, fp, indent=2, ensure_ascii=False)
		self.config_path = config_path

	def config_for_render(self) -> ProjectConfig:
		config = copy.deepcopy(self.config)
		config.setdefault("assets", {})
		config["assets"]["base_dir"] = str(self.assets_dir.resolve())
		return config
