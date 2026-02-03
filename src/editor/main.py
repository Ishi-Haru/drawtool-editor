from __future__ import annotations

import sys
from pathlib import Path

import tkinter as tk


def _ensure_src_on_path() -> None:
	src_dir = Path(__file__).resolve().parents[1]
	if str(src_dir) not in sys.path:
		sys.path.insert(0, str(src_dir))


def main() -> None:
	_ensure_src_on_path()
	from editor.app import DrawToolEditorApp

	root = tk.Tk()
	DrawToolEditorApp(root)
	root.mainloop()


if __name__ == "__main__":
	main()
