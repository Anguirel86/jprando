import io
import tkinter as tk
from collections.abc import Callable
from enum import Enum
from itertools import groupby
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import final

from jprando.options.options import (
    CLIArgs,
    JPFlags,
    OptionFieldSpec,
    OptionsException,
    iter_option_fields,
    parse_settings_file,
)

WidgetVar = tk.BooleanVar | tk.IntVar | tk.StringVar


@final
class Tooltip:
    """
    Lightweight hover tooltip for any tkinter/ttk widget.
    """

    def __init__(self, widget: tk.Widget, text: str, delay_ms: int = 400) -> None:
        self._widget = widget
        self._text = text
        self._delay_ms = delay_ms
        self._after_id: str | None = None
        self._tip_window: tk.Toplevel | None = None

        _ = self._widget.bind("<Enter>", self._schedule, add="+")
        _ = self._widget.bind("<Leave>", self._hide, add="+")
        _ = self._widget.bind("<ButtonPress>", self._hide, add="+")

    def _schedule(self, _event: tk.Event) -> None:
        self._cancel()
        self._after_id = self._widget.after(self._delay_ms, self._show)

    def _cancel(self) -> None:
        if self._after_id is not None:
            self._widget.after_cancel(self._after_id)
            self._after_id = None

    def _show(self) -> None:
        if self._tip_window is not None or not self._text:
            return

        x = self._widget.winfo_rootx() + 16
        y = self._widget.winfo_rooty() + self._widget.winfo_height() + 4

        tip = tk.Toplevel(self._widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{x}+{y}")

        label = tk.Label(
            tip,
            text=self._text,
            justify="left",
            background="#ffffe0",
            foreground="#000000",
            relief="solid",
            borderwidth=1,
            padx=6,
            pady=3,
            wraplength=320,
        )
        label.pack()
        self._tip_window = tip

    def _hide(self, _event: tk.Event | None = None) -> None:
        self._cancel()
        if self._tip_window is not None:
            self._tip_window.destroy()
            self._tip_window = None


@final
class JPRandoGUI(tk.Tk):
    def __init__(self, generate_function: Callable[[CLIArgs, JPFlags], None]) -> None:
        super().__init__()
        self.generate_function = generate_function
        self.title("JPRando - Jurassic Park Randomizer")
        self.resizable(False, False)

        self.flags = JPFlags()
        self._widget_vars: dict[str, tuple[OptionFieldSpec, WidgetVar]] = {}

        # Top-level file & seed variables
        self.input_rom_var = tk.StringVar()
        self.output_rom_var = tk.StringVar()
        self.seed_var = tk.StringVar()

        self._build_ui()

    def _build_ui(self) -> None:
        root_frame = ttk.Frame(self, padding=12)
        root_frame.grid(row=0, column=0, sticky="nsew")

        # 1. File & Seed Configuration Section
        file_frame = ttk.LabelFrame(root_frame, text="ROM & Seed", padding=10)
        file_frame.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        _ = file_frame.columnconfigure(1, weight=1)

        self._add_file_row(file_frame, 0, "Input ROM:", self.input_rom_var, self._browse_input_rom)
        self._add_file_row(file_frame, 1, "Output ROM:", self.output_rom_var, self._browse_output_rom)

        ttk.Label(file_frame, text="Seed:").grid(row=2, column=0, sticky="w", pady=3)
        ttk.Entry(file_frame, textvariable=self.seed_var, width=42).grid(
            row=2, column=1, columnspan=2, sticky="ew", padx=(8, 0), pady=3
        )

        # 2. Auto-Generated Option Sections from JPFlags
        row_idx = 1
        for group_title, group_specs in groupby(iter_option_fields(self.flags), key=lambda s: s.group_title):
            section = ttk.LabelFrame(root_frame, text=group_title, padding=10)
            section.grid(row=row_idx, column=0, sticky="ew", pady=(0, 10))
            _ = section.columnconfigure(1, weight=1)

            for field_row, spec in enumerate(group_specs):
                self._add_option_widget(section, field_row, spec)

            row_idx += 1

        # 3. Action Buttons (Load Preset, Save Preset, Generate)
        btn_frame = ttk.Frame(root_frame)
        btn_frame.grid(row=row_idx, column=0, sticky="ew", pady=(4, 0))

        ttk.Button(btn_frame, text="Load Preset (.toml)", command=self._load_preset).pack(side="left")
        ttk.Button(btn_frame, text="Save Preset (.toml)", command=self._save_preset).pack(side="left", padx=(6, 0))
        ttk.Button(btn_frame, text="Generate ROM", command=self._on_generate).pack(side="right")

    def _add_file_row(
        self,
        parent: ttk.LabelFrame,
        row: int,
        label: str,
        var: tk.StringVar,
        browse_cb: object,
    ) -> None:
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", pady=3)
        ttk.Entry(parent, textvariable=var, width=34).grid(row=row, column=1, sticky="ew", padx=8, pady=3)
        if callable(browse_cb):
            ttk.Button(parent, text="Browse...", command=browse_cb).grid(row=row, column=2, pady=3)

    def _add_option_widget(self, parent: ttk.LabelFrame, row: int, spec: OptionFieldSpec) -> None:
        label_text = spec.name.replace("_", " ").title()
        target_widgets: list[tk.Widget] = []

        if spec.kind == "bool" and isinstance(spec.default, bool):
            var = tk.BooleanVar(value=spec.default)
            cb = ttk.Checkbutton(parent, text=label_text, variable=var)
            cb.grid(row=row, column=0, columnspan=2, sticky="w", pady=2)
            target_widgets.append(cb)
            self._widget_vars[spec.name] = (spec, var)

        elif spec.kind == "int" and isinstance(spec.default, int):
            var = tk.IntVar(value=spec.default)
            lbl = ttk.Label(parent, text=f"{label_text}:")
            lbl.grid(row=row, column=0, sticky="w", pady=2)
            spin = ttk.Spinbox(
                parent,
                from_=spec.min_val if spec.min_val is not None else 0,
                to=spec.max_val if spec.max_val is not None else 999,
                textvariable=var,
                width=8,
            )
            spin.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
            target_widgets.extend([lbl, spin])
            self._widget_vars[spec.name] = (spec, var)

        elif spec.kind == "enum" and spec.enum_type is not None and isinstance(spec.default, Enum):
            choices = [e.name.lower() for e in spec.enum_type]
            var = tk.StringVar(value=spec.default.name.lower())
            lbl = ttk.Label(parent, text=f"{label_text}:")
            lbl.grid(row=row, column=0, sticky="w", pady=2)
            combo = ttk.Combobox(parent, textvariable=var, values=choices, state="readonly", width=16)
            combo.grid(row=row, column=1, sticky="w", padx=(12, 0), pady=2)
            target_widgets.extend([lbl, combo])
            self._widget_vars[spec.name] = (spec, var)

        if spec.help_text:
            for w in target_widgets:
                _ = Tooltip(w, spec.help_text)

    def _sync_widgets_to_flags(self) -> None:
        """Write current widget values back onto `self.flags` and validate."""
        for spec, var in self._widget_vars.values():
            if isinstance(var, tk.BooleanVar):
                spec.set_value(var.get())  # var.get() is strictly `bool`
            elif isinstance(var, tk.IntVar):
                try:
                    spec.set_value(var.get())  # var.get() is strictly `int`
                except tk.TclError as e:
                    raise OptionsException(f"Invalid integer for {spec.name}") from e
            elif spec.kind == "enum" and spec.enum_type is not None:
                # `var` is narrowed to `tk.StringVar`, so var.get() is strictly `str`
                spec.set_value(spec.enum_type[var.get().upper()])

        _ = self.flags.validate()

    def _sync_flags_to_widgets(self) -> None:
        """Refresh widget values after loading a TOML preset into `self.flags`."""
        for spec, var in self._widget_vars.values():
            val = spec.get_value()
            if isinstance(var, tk.BooleanVar) and isinstance(val, bool):
                var.set(val)
            elif isinstance(var, tk.IntVar) and isinstance(val, int) and not isinstance(val, bool):
                var.set(val)
            elif isinstance(var, tk.StringVar) and isinstance(val, Enum):
                var.set(val.name.lower())

    def _browse_input_rom(self) -> None:
        path = filedialog.askopenfilename(
            title="Select Vanilla Jurassic Park ROM",
            filetypes=[("SNES ROMs", "*.sfc *.smc"), ("All Files", "*.*")],
        )
        if path:
            self.input_rom_var.set(path)
            if not self.output_rom_var.get():
                p = Path(path)
                self.output_rom_var.set(str(p.with_name(f"{p.stem}_rando{p.suffix}")))

    def _browse_output_rom(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Randomized ROM As",
            defaultextension=".sfc",
            filetypes=[("SNES ROMs", "*.sfc *.smc"), ("All Files", "*.*")],
        )
        if path:
            self.output_rom_var.set(path)

    def _load_preset(self) -> None:
        path = filedialog.askopenfilename(
            title="Load Settings Preset",
            filetypes=[("TOML Files", "*.toml"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            new_flags = JPFlags()
            parse_settings_file(path, new_flags)
            # Copy loaded values onto self.flags targets
            for src_spec, dst_spec in zip(iter_option_fields(new_flags), iter_option_fields(self.flags), strict=True):
                setattr(dst_spec.target, dst_spec.name, getattr(src_spec.target, src_spec.name))
            self._sync_flags_to_widgets()
        except Exception as e:
            _ = messagebox.showerror("Failed to Load Preset", str(e))

    def _save_preset(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Save Settings Preset",
            defaultextension=".toml",
            filetypes=[("TOML Files", "*.toml"), ("All Files", "*.*")],
        )
        if not path:
            return
        try:
            self._sync_widgets_to_flags()
            buffer = io.StringIO()
            for spec in iter_option_fields(self.flags):
                val = spec.get_value()
                _ = buffer.write(f"# {spec.help_text}\n")
                if isinstance(val, bool):
                    _ = buffer.write(f"{spec.name} = {str(val).lower()}\n\n")
                elif isinstance(val, int):
                    _ = buffer.write(f"{spec.name} = {val}\n\n")
                elif isinstance(val, Enum):  # pyright: ignore[reportUnnecessaryIsInstance]
                    _ = buffer.write(f'{spec.name} = "{val.name.lower()}"\n\n')
            _ = Path(path).write_text(buffer.getvalue(), encoding="utf-8")
        except Exception as e:
            _ = messagebox.showerror("Failed to Save Preset", str(e))

    def _on_generate(self) -> None:
        try:
            self._sync_widgets_to_flags()
            cli_args = CLIArgs(
                input_file=self.input_rom_var.get().strip() or None,
                output_file=self.output_rom_var.get().strip() or None,
                seed=self.seed_var.get().strip() or None,
            )
            if not cli_args.input_file or not cli_args.output_file:
                raise OptionsException("Please select both an Input ROM and an Output ROM path.")

            self.generate_function(cli_args, self.flags)
            _ = messagebox.showinfo("Success", "ROM generated successfully. Welcome to Jurassic Park!")
        except Exception as e:
            _ = messagebox.showerror("Generation Error", str(e))
