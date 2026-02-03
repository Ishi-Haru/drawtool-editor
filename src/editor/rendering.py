from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path
from typing import Optional

from .model import ProjectConfig

try:
	from drawtool.renderer import FigureRenderer
except Exception as exc:  # pragma: no cover - handled at runtime
	FigureRenderer = None  # type: ignore[assignment]
	_DRAWTOOL_IMPORT_ERROR = exc
else:
	_DRAWTOOL_IMPORT_ERROR = None


class DrawtoolRenderer:
	def render(self, config: ProjectConfig, output_path: Optional[Path], output_dir: Path) -> Path:
		if FigureRenderer is None:
			raise RuntimeError(
				f"drawtool could not be imported: {_DRAWTOOL_IMPORT_ERROR}"
			)

		with tempfile.TemporaryDirectory() as tmp_dir:
			tmp_config = Path(tmp_dir) / "config.json"
			tmp_output = Path(tmp_dir) / "preview.png"
			with open(tmp_config, "w", encoding="utf-8") as fp:
				json.dump(config, fp, indent=2, ensure_ascii=False)

			renderer = FigureRenderer(tmp_config)
			output = renderer.render(output_path or tmp_output)

			if output_path is None:
				local_copy = output_dir / "_preview.png"
				shutil.copy2(output, local_copy)
				return local_copy
			return Path(output)
