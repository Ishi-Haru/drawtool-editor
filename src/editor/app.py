from __future__ import annotations

import shutil
from pathlib import Path
from typing import Optional
import traceback

import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

from PIL import Image, ImageTk

from .model import (
	ElementCfg,
	ElementSelection,
	LayerSelection,
	clone_element,
	get_layers,
	get_layer_elements,
	add_layer,
	delete_layer,
)
from .project import ProjectState
from .rendering import DrawtoolRenderer


class DrawToolEditorApp:
	def __init__(self, root: tk.Tk) -> None:
		self.root = root
		self.root.title("drawtool editor")
		self.root.geometry("1200x800")

		project_root = Path(__file__).resolve().parents[2]
		self.project = ProjectState.create(project_root)
		self.renderer = DrawtoolRenderer()

		self.preview_image: Optional[ImageTk.PhotoImage] = None
		self.selected: Optional[ElementSelection] = None
		self.selected_layer: Optional[LayerSelection] = None

		self._build_ui()
		self._refresh_element_list()
		self._render_preview()

	def _build_ui(self) -> None:
		self._build_menu()

		main_frame = ttk.Frame(self.root)
		main_frame.pack(fill=tk.BOTH, expand=True)

		sidebar = ttk.Frame(main_frame, width=260)
		sidebar.pack(side=tk.LEFT, fill=tk.Y)

		self.preview_frame = ttk.Frame(main_frame)
		self.preview_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

		prop_frame = ttk.Frame(main_frame, width=320)
		prop_frame.pack(side=tk.RIGHT, fill=tk.Y)

		self._build_sidebar(sidebar)
		self._build_preview(self.preview_frame)
		self._build_properties(prop_frame)

	def _build_menu(self) -> None:
		menu = tk.Menu(self.root)

		file_menu = tk.Menu(menu, tearoff=0)
		file_menu.add_command(label="New", command=self._new_project)
		file_menu.add_command(label="Open Config...", command=self._open_config)
		file_menu.add_command(label="Save Config", command=self._save_config)
		file_menu.add_command(label="Save Config As...", command=self._save_config_as)
		file_menu.add_separator()
		file_menu.add_command(label="Export PNG", command=self._export_png)
		file_menu.add_separator()
		file_menu.add_command(label="Exit", command=self.root.quit)

		menu.add_cascade(label="File", menu=file_menu)
		self.root.config(menu=menu)

	def _build_sidebar(self, parent: ttk.Frame) -> None:
		toolbar = ttk.LabelFrame(parent, text="Tools")
		toolbar.pack(fill=tk.X, padx=8, pady=8)

		ttk.Button(toolbar, text="Add Layer", command=self._add_layer).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Button(toolbar, text="Delete Layer", command=self._delete_layer).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Separator(toolbar, orient="horizontal").pack(fill=tk.X, padx=6, pady=4)
		ttk.Button(toolbar, text="Add Text", command=self._add_text).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Button(toolbar, text="Add Image", command=self._add_image).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Button(toolbar, text="Delete", command=self._delete_element).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Button(toolbar, text="Bring Forward", command=self._bring_forward).pack(
			fill=tk.X, padx=6, pady=4
		)
		ttk.Button(toolbar, text="Send Backward", command=self._send_backward).pack(
			fill=tk.X, padx=6, pady=4
		)

		list_frame = ttk.LabelFrame(parent, text="Layers & Elements")
		list_frame.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

		# Use Treeview instead of Listbox
		self.element_tree = ttk.Treeview(list_frame, height=20, show="tree")
		self.element_tree.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
		self.element_tree.bind("<<TreeviewSelect>>", self._on_tree_select)

	def _build_preview(self, parent: ttk.Frame) -> None:
		control = ttk.Frame(parent)
		control.pack(fill=tk.X, padx=8, pady=6)

		ttk.Button(control, text="Render Preview", command=self._render_preview).pack(
			side=tk.LEFT, padx=6
		)

		self.canvas_info = ttk.Label(control, text="Canvas: 1280 x 720")
		self.canvas_info.pack(side=tk.LEFT, padx=12)

		self.preview_label = ttk.Label(parent)
		self.preview_label.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

	def _build_properties(self, parent: ttk.Frame) -> None:
		self.props = {}

		canvas_box = ttk.LabelFrame(parent, text="Canvas")
		canvas_box.pack(fill=tk.X, padx=8, pady=8)

		self._add_prop_entry(canvas_box, "canvas_width", "Width")
		self._add_prop_entry(canvas_box, "canvas_height", "Height")
		self._add_prop_entry(canvas_box, "canvas_bg", "Background")

		ttk.Button(canvas_box, text="Apply Canvas", command=self._apply_canvas).pack(
			fill=tk.X, padx=6, pady=6
		)

		element_box = ttk.LabelFrame(parent, text="Element Properties")
		element_box.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

		self._add_prop_entry(element_box, "layer_order", "Layer Order")
		self._add_prop_entry(element_box, "type", "Type", state="disabled")
		self._add_prop_entry(element_box, "id", "ID", state="disabled")
		self._add_prop_entry(element_box, "x", "X")
		self._add_prop_entry(element_box, "y", "Y")
		self._add_prop_entry(element_box, "z", "Z")
		self._add_prop_choice(
			element_box,
			"anchor_h",
			"Anchor H",
			values=["", "left", "center", "right"],
		)
		self._add_prop_choice(
			element_box,
			"anchor_v",
			"Anchor V",
			values=["", "top", "middle", "bottom"],
		)
		self._add_prop_entry(element_box, "rotation", "Rotation")
		self._add_prop_entry(element_box, "alpha", "Alpha")

		self._add_prop_entry(element_box, "text", "Text")
		self._add_prop_entry(element_box, "font_size", "Font Size")
		self._add_prop_entry(element_box, "font_color", "Font Color")
		self._add_prop_choice(
			element_box,
			"font_bold",
			"Bold",
			values=["", "true", "false"],
		)
		self._add_prop_choice(
			element_box,
			"font_align",
			"Align",
			values=["", "left", "center", "right"],
		)

		self._add_prop_entry(element_box, "image_path", "Image Path")
		self._add_prop_entry(element_box, "scale", "Scale")

		ttk.Button(element_box, text="Apply Element", command=self._apply_element).pack(
			fill=tk.X, padx=6, pady=6
		)

		ttk.Button(element_box, text="Duplicate", command=self._duplicate_element).pack(
			fill=tk.X, padx=6, pady=4
		)

	def _add_prop_entry(
		self, parent: ttk.Frame, key: str, label: str, state: str = "normal"
	) -> None:
		frame = ttk.Frame(parent)
		frame.pack(fill=tk.X, padx=6, pady=2)

		ttk.Label(frame, text=label, width=12).pack(side=tk.LEFT)
		var = tk.StringVar()
		entry = ttk.Entry(frame, textvariable=var, state=state)
		entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
		# Bind Return key to apply depending on the field and clear focus
		if "canvas" in key:
			entry.bind(
				"<Return>",
				lambda e: (self._apply_canvas(), self.root.focus_set()),
			)
		else:
			entry.bind(
				"<Return>",
				lambda e: (self._apply_element(), self.root.focus_set()),
			)
		self.props[key] = var

	def _add_prop_choice(
		self,
		parent: ttk.Frame,
		key: str,
		label: str,
		values: list[str],
		state: str = "readonly",
	) -> None:
		frame = ttk.Frame(parent)
		frame.pack(fill=tk.X, padx=6, pady=2)

		ttk.Label(frame, text=label, width=12).pack(side=tk.LEFT)
		var = tk.StringVar()
		combo = ttk.Combobox(
			frame,
			textvariable=var,
			values=values,
			state=state,
		)
		combo.pack(side=tk.LEFT, fill=tk.X, expand=True)
		# Bind Return key to apply element and clear focus
		combo.bind(
			"<Return>",
			lambda e: (self._apply_element(), self.root.focus_set()),
		)
		self.props[key] = var

	def _layer_elements(self) -> list[ElementCfg]:
		"""Get elements from currently selected layer, or first layer if none selected."""
		layer_idx = self.selected_layer.index if self.selected_layer else 0
		return get_layer_elements(self.project.config, layer_idx)

	def _refresh_element_list(self) -> None:
		# Clear tree
		for item in self.element_tree.get_children():
			self.element_tree.delete(item)

		# Populate tree with layers and elements
		layers = get_layers(self.project.config)
		for layer_idx, layer in enumerate(layers):
			layer_id = layer.get("id", f"layer_{layer_idx}")
			layer_order = layer.get("order", 0)
			layer_node = self.element_tree.insert(
				"", "end", text=f"{layer_id} (order: {layer_order})", tags=("layer",), values=(layer_idx,)
			)

			elements = layer.get("elements", [])
			for elem_idx, element in enumerate(elements):
				elem_type = element.get("type", "?")
				elem_id = element.get("id", "")
				elem_z = element.get("z", 0)
				self.element_tree.insert(
					layer_node,
					"end",
					text=f"  {elem_type} | {elem_id} (z: {elem_z})",
					tags=("element",),
					values=(layer_idx, elem_idx),
				)

	def _set_canvas_fields(self) -> None:
		canvas = self.project.config["canvas"]
		self.props["canvas_width"].set(str(canvas.get("width", 0)))
		self.props["canvas_height"].set(str(canvas.get("height", 0)))
		self.props["canvas_bg"].set(str(canvas.get("background", "#FFFFFF")))
		self.canvas_info.config(
			text=f"Canvas: {canvas.get('width', 0)} x {canvas.get('height', 0)}"
		)

	def _new_project(self) -> None:
		self.project.reset()
		self.selected = None
		self._refresh_element_list()
		self._set_canvas_fields()
		self._clear_element_fields()
		self._render_preview()

	def _open_config(self) -> None:
		path = filedialog.askopenfilename(
			title="Open drawtool config",
			filetypes=[("JSON", "*.json")],
		)
		if not path:
			return
		try:
			self.project.load_config(Path(path))
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Open failed", str(exc))
			return

		self.selected = None
		self._refresh_element_list()
		self._set_canvas_fields()
		self._clear_element_fields()
		self._render_preview()

	def _save_config(self) -> None:
		path = self.project.config_path
		if not path:
			self._save_config_as()
			return
		self._write_config(path)

	def _save_config_as(self) -> None:
		parent_dir = filedialog.askdirectory(title="Select project location")
		if not parent_dir:
			return
		project_name = simpledialog.askstring("Project Name", "Enter project name")
		if not project_name:
			return

		project_dir = Path(parent_dir) / project_name
		if project_dir.exists():
			if not messagebox.askyesno(
				"Overwrite?",
				f"{project_dir} already exists. Use this folder?",
			):
				return

		project_dir.mkdir(parents=True, exist_ok=True)
		self.project.set_project_dir(project_dir)
		config_path = project_dir / "project.json"
		self._write_config(config_path)

	def _write_config(self, path: Path) -> None:
		try:
			self.project.save_config(path)
			messagebox.showinfo("Saved", f"Saved to {path}")
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Save failed", str(exc))

	def _export_png(self) -> None:
		output = filedialog.asksaveasfilename(
			title="Export PNG",
			defaultextension=".png",
			filetypes=[("PNG", "*.png")],
		)
		if not output:
			return
		try:
			self._render_with_drawtool(Path(output))
			messagebox.showinfo("Exported", f"Exported to {output}")
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Export failed", str(exc))

	def _add_layer(self) -> None:
		layer_id = simpledialog.askstring("New Layer", "Enter layer ID")
		if not layer_id:
			return
		add_layer(self.project.config, layer_id)
		self._refresh_element_list()

	def _delete_layer(self) -> None:
		if not self.selected_layer:
			messagebox.showwarning("No Selection", "Please select a layer to delete")
			return
		try:
			delete_layer(self.project.config, self.selected_layer.index)
			self.selected_layer = None
			self.selected = None
			self._refresh_element_list()
			self._clear_element_fields()
			self._render_preview()
		except ValueError as e:
			messagebox.showerror("Cannot Delete", str(e))

	def _add_text(self) -> None:
		text = simpledialog.askstring("Text", "Enter text")
		if text is None:
			return
		element: ElementCfg = {
			"type": "text",
			"id": f"text_{len(self._layer_elements()) + 1}",
			"x": 100,
			"y": 100,
			"text": text,
			"font": {
				"size": 32,
				"color": "#000000",
				"bold": False,
				"align": "left",
			},
		}
		self._layer_elements().append(element)
		self._refresh_element_list()
		self._render_preview()

	def _add_image(self) -> None:
		path = filedialog.askopenfilename(
			title="Select image",
			filetypes=[("Image files", "*.png;*.jpg;*.jpeg;*.bmp;*.gif")],
		)
		if not path:
			return
		src = Path(path)
		dest = self.project.assets_dir / src.name
		try:
			if src.resolve() != dest.resolve():
				shutil.copy2(src, dest)
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Copy failed", str(exc))
			return

		element: ElementCfg = {
			"type": "image",
			"id": f"image_{len(self._layer_elements()) + 1}",
			"path": dest.name,
			"x": 100,
			"y": 100,
			"scale": 1.0,
			"alpha": 255,
			"rotation": 0,
		}
		self._layer_elements().append(element)
		self._refresh_element_list()
		self._render_preview()

	def _delete_element(self) -> None:
		if not self.selected:
			return
		layer_idx = self.selected.layer_index
		elements = get_layer_elements(self.project.config, layer_idx)
		elements.pop(self.selected.element_index)
		self.selected = None
		self._refresh_element_list()
		self._clear_element_fields()
		self._render_preview()

	def _duplicate_element(self) -> None:
		if not self.selected:
			return
		element = clone_element(self.selected.element)
		element["id"] = f"{element.get('id', 'copy')}_copy"
		element["x"] = int(element.get("x", 0)) + 20
		element["y"] = int(element.get("y", 0)) + 20
		layer_idx = self.selected.layer_index
		get_layer_elements(self.project.config, layer_idx).append(element)
		self._refresh_element_list()
		self._render_preview()

	def _bring_forward(self) -> None:
		if not self.selected:
			return
		element = self.selected.element
		element["z"] = int(element.get("z", 0)) + 1
		self._refresh_element_list()
		self._render_preview()

	def _send_backward(self) -> None:
		if not self.selected:
			return
		element = self.selected.element
		element["z"] = int(element.get("z", 0)) - 1
		self._refresh_element_list()
		self._render_preview()

	def _on_tree_select(self, _: tk.Event) -> None:
		selection = self.element_tree.selection()
		if not selection:
			return

		item = selection[0]
		tags = self.element_tree.item(item, "tags")
		values = self.element_tree.item(item, "values")

		if "layer" in tags:
			# Layer selected
			layer_idx = int(values[0])
			layers = get_layers(self.project.config)
			self.selected_layer = LayerSelection(index=layer_idx, layer=layers[layer_idx])
			self.selected = None
			self._populate_layer_fields(layers[layer_idx])
		elif "element" in tags:
			# Element selected
			layer_idx, elem_idx = int(values[0]), int(values[1])
			element = get_layer_elements(self.project.config, layer_idx)[elem_idx]
			self.selected = ElementSelection(
				layer_index=layer_idx, element_index=elem_idx, element=element
			)
			self.selected_layer = None
			self._populate_element_fields(element, layer_idx)

	def _populate_layer_fields(self, layer: dict) -> None:
		# Show layer properties
		self.props["layer_order"].set(str(layer.get("order", 0)))
		# Clear element fields
		for key in (
			"type",
			"id",
			"x",
			"y",
			"z",
			"anchor_h",
			"anchor_v",
			"rotation",
			"alpha",
			"text",
			"font_size",
			"font_color",
			"font_bold",
			"font_align",
			"image_path",
			"scale",
		):
			self.props[key].set("")

	def _populate_element_fields(self, element: ElementCfg, layer_idx: int) -> None:
		layers = get_layers(self.project.config)
		self.props["layer_order"].set(str(layers[layer_idx].get("order", 0)))
		self.props["type"].set(element.get("type", ""))
		self.props["id"].set(element.get("id", ""))
		self.props["x"].set(str(element.get("x", "")))
		self.props["y"].set(str(element.get("y", "")))
		self.props["z"].set(str(element.get("z", 0)))
		self.props["anchor_h"].set(str(element.get("anchor_h", "")))
		self.props["anchor_v"].set(str(element.get("anchor_v", "")))
		self.props["rotation"].set(str(element.get("rotation", 0)))
		self.props["alpha"].set(str(element.get("alpha", 255)))

		if element.get("type") == "text":
			font = element.get("font", {})
			# Convert actual newlines to \n for display
			text = element.get("text", "").replace("\n", "\\n")
			self.props["text"].set(text)
			self.props["font_size"].set(str(font.get("size", "")))
			self.props["font_color"].set(str(font.get("color", "")))
			self.props["font_bold"].set(str(font.get("bold", "")))
			self.props["font_align"].set(str(font.get("align", "")))
			self.props["image_path"].set("")
			self.props["scale"].set("")
		elif element.get("type") == "image":
			self.props["text"].set("")
			self.props["font_size"].set("")
			self.props["font_color"].set("")
			self.props["font_bold"].set("")
			self.props["font_align"].set("")
			self.props["image_path"].set(str(element.get("path", "")))
			self.props["scale"].set(str(element.get("scale", 1.0)))
		else:
			self._clear_element_fields()

	def _clear_element_fields(self) -> None:
		for key in (
			"layer_order",
			"type",
			"id",
			"x",
			"y",
			"z",
			"anchor_h",
			"anchor_v",
			"rotation",
			"alpha",
			"text",
			"font_size",
			"font_color",
			"font_bold",
			"font_align",
			"image_path",
			"scale",
		):
			self.props[key].set("")

	def _apply_canvas(self) -> None:
		canvas = self.project.config["canvas"]
		try:
			canvas["width"] = int(self.props["canvas_width"].get())
			canvas["height"] = int(self.props["canvas_height"].get())
			canvas["background"] = self.props["canvas_bg"].get()
		except ValueError:
			messagebox.showerror("Invalid", "Canvas width/height must be integers")
			return
		self._set_canvas_fields()
		self._render_preview()

	def _apply_element(self) -> None:
		# Check if layer is selected
		if self.selected_layer and not self.selected:
			# Applying layer properties
			layer_order_str = self.props["layer_order"].get()
			if layer_order_str:
				try:
					layers = get_layers(self.project.config)
					layers[self.selected_layer.index]["order"] = int(layer_order_str)
					self._refresh_element_list()
					self._render_preview()
					return
				except ValueError:
					messagebox.showerror("Invalid", "Layer order must be an integer")
					return

		if not self.selected:
			return
		element = self.selected.element

		try:
			element["x"] = int(self.props["x"].get())
			element["y"] = int(self.props["y"].get())
		except ValueError:
			messagebox.showerror("Invalid", "X/Y must be integers")
			return

		z_value = self.props["z"].get()
		element["z"] = int(z_value) if z_value != "" else 0
		if self.props["anchor_h"].get():
			element["anchor_h"] = self.props["anchor_h"].get()
		if self.props["anchor_v"].get():
			element["anchor_v"] = self.props["anchor_v"].get()

		rotation = self.props["rotation"].get()
		if rotation:
			element["rotation"] = float(rotation)
		alpha = self.props["alpha"].get()
		if alpha:
			element["alpha"] = int(alpha)

		if element.get("type") == "text":
			# Convert \n in input to actual newlines
			text = self.props["text"].get().replace("\\n", "\n")
			element["text"] = text
			font = element.setdefault("font", {})
			size = self.props["font_size"].get()
			if size:
				font["size"] = int(size)
			color = self.props["font_color"].get()
			if color:
				font["color"] = color
			bold = self.props["font_bold"].get()
			if bold:
				font["bold"] = bold.lower() in {"true", "1", "yes"}
			align = self.props["font_align"].get()
			if align:
				font["align"] = align
		elif element.get("type") == "image":
			path = self.props["image_path"].get()
			if path:
				element["path"] = path
			scale = self.props["scale"].get()
			if scale:
				element["scale"] = float(scale)

		self._refresh_element_list()
		self._render_preview()

	def _render_preview(self) -> None:
		self._set_canvas_fields()
		try:
			output = self._render_with_drawtool(None)
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Render failed", str(exc))
			return

		try:
			image = Image.open(output)
		except Exception as exc:
			traceback.print_exc()
			messagebox.showerror("Preview failed", str(exc))
			return

		self.preview_frame.update_idletasks()
		preview_width = self.preview_frame.winfo_width() or 800
		preview_height = self.preview_frame.winfo_height() or 600
		preview_width = max(preview_width - 24, 1)
		preview_height = max(preview_height - 24, 1)

		scale = min(
			preview_width / image.width,
			preview_height / image.height,
			1.0,
		)
		new_size = (
			max(int(image.width * scale), 1),
			max(int(image.height * scale), 1),
		)
		image = image.resize(new_size, Image.LANCZOS)
		self.preview_image = ImageTk.PhotoImage(image)
		self.preview_label.config(image=self.preview_image)

	def _render_with_drawtool(self, output_path: Optional[Path]) -> Path:
		config = self.project.config_for_render()
		return self.renderer.render(config, output_path, self.project.output_dir)
