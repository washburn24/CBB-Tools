"""Tkinter front end. Every analysis registered below appears in the drop-down, with a form built
from its signature (type hints pick the widget: bool -> checkbox, `choices` -> drop-down)."""

import ast
import contextlib
import inspect
import io
import json
import re
import threading
import time
import traceback
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from . import commands, config

DEFAULT_GEOMETRY = "1080x1520"

# ---------------------------------------------------------------- Function registry
FUNCTIONS = {}  # display name -> {"func", "description", "choices"}


def register(name, description="", choices=None):
    """Decorator that adds a function to the drop-down menu.
    choices: optional dict mapping a parameter name to a list of allowed values;
             that parameter is shown as a drop-down instead of a text box.
    """
    def wrapper(func):
        FUNCTIONS[name] = {"func": func, "description": description or (func.__doc__ or "").strip(),
                           "choices": choices or {}}
        return func
    return wrapper


CURRENT = str(config.CURRENT_SEASON)
SEASONS = [str(y) for y in range(config.CURRENT_SEASON, config.FIRST_TORVIK_SEASON - 1, -1)]
SEASON_CHOICES = SEASONS + ["Since " + y for y in SEASONS[1:]]
MIN_DEFAULT, MAX_DEFAULT = float(config.MIN_SPREAD), float(config.MAX_SPREAD)


@register("Scan Games", "Get analytics for today's games, an arbitrary date (2/3/24), or a team's season")
def scan_games(Date_or_Team: str = "Today", Verbose: bool = True):
    commands.scan(Date_or_Team, Verbose)


@register("Year To Date", "Show analytics and Vegas performance for the current season")
def year_to_date(Min_Spread: float = MIN_DEFAULT, Max_Spread: float = MAX_DEFAULT):
    commands.backtest(CURRENT, Min_Spread, Max_Spread)
    commands.vegas_history(CURRENT, "", Min_Spread, Max_Spread)


@register("Vegas Point Spread History", "Favorites' cover record by season or range, or one team's ATS record",
          choices={"Season": SEASON_CHOICES})
def vegas_history(Season: str = CURRENT, Team: str = "", Min_Spread: float = MIN_DEFAULT,
                  Max_Spread: float = MAX_DEFAULT):
    commands.vegas_history(Season, Team, Min_Spread, Max_Spread)


@register("Backtest Models (Drop Down)", "Show analytics performance by season or range",
          choices={"Season": SEASON_CHOICES})
def backtest_list(Season: str = CURRENT, Min_Spread: float = MIN_DEFAULT, Max_Spread: float = MAX_DEFAULT,
                  Show_Disagreements: bool = False):
    commands.backtest(Season, Min_Spread, Max_Spread, Show_Disagreements)


@register("Backtest Models (Free Form)", "Show analytics performance for a season or range like 2008-2026")
def backtest_free(Seasons: str = "%d-%s" % (config.CURRENT_SEASON - 1, CURRENT), Min_Spread: float = MIN_DEFAULT,
                  Max_Spread: float = MAX_DEFAULT, Show_Disagreements: bool = False):
    commands.backtest(Seasons, Min_Spread, Max_Spread, Show_Disagreements)


@register("Specific Matchup", "KenPom and Torvik spreads for a game between any two teams", choices={"Season": SEASONS})
def specific_matchup(Home: str = "Kansas", Away: str = "Kansas St.", Neutral_Site: bool = False,
                     Season: str = CURRENT):
    commands.matchup(Away, Home, Neutral_Site, Season)


@register("Team Name Self Test", "List team names from a past season that don't match current names",
          choices={"Season": SEASONS[1:]})
def team_name_self_test(Season: str = str(config.FIRST_TORVIK_SEASON)):
    commands.team_name_self_test(Season)


# ---------------------------------------------------------------- Argument conversion
LITERAL_TYPES = (list, dict, tuple, set)
EXAMPLES = {list: "[1, 2]", dict: '{"a": 1}', tuple: "(1, 2)", set: "{1, 2}"}


def convert_value(text, param):
    """Convert the text typed in a field to the parameter's type."""
    ann = param.annotation
    if isinstance(ann, str):  # `from __future__ import annotations` keeps hints as strings
        ann = {"int": int, "float": float, "str": str, "bool": bool, "list": list,
               "dict": dict, "tuple": tuple, "set": set}.get(ann, inspect.Parameter.empty)
    if text == "":
        if param.default is not inspect.Parameter.empty:
            return param.default
        raise ValueError("is required")
    if ann in (int, float, str):
        try:
            return ann(text)
        except ValueError:
            raise ValueError(f"must be a valid {ann.__name__}") from None
    if ann in LITERAL_TYPES:
        try:
            value = ast.literal_eval(text)
        except (ValueError, SyntaxError):
            raise ValueError(f"must be a {ann.__name__} literal, e.g. {EXAMPLES[ann]}") from None
        if not isinstance(value, ann):
            raise ValueError(f"must be a {ann.__name__}")
        return value
    try:  # No (or unknown) type hint: try a Python literal, fall back to plain text
        return ast.literal_eval(text)
    except (ValueError, SyntaxError):
        return text


def _annotation(param):
    ann = param.annotation
    if isinstance(ann, str):
        return {"bool": bool, "int": int, "float": float, "str": str}.get(ann, ann)
    return ann


# ---------------------------------------------------------------- GUI
class _LiveWriter(io.TextIOBase):
    """Redirects print() output to the GUI, thread-safely. Not a terminal, so output has no color codes."""

    def __init__(self, app):
        self.app = app

    def write(self, s):
        self.app.after(0, self.app.append_output, s)
        return len(s)


class CollegeBasketballApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("College Basketball Analytics")
        self.minsize(500, 380)
        self._restore_window()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.arg_widgets = {}  # param name -> (Parameter, tk variable)

        top = ttk.Frame(self, padding=10)
        top.pack(fill="x")
        ttk.Label(top, text="Choose Analysis Type:").pack(side="left")
        self.selected = tk.StringVar()
        self.combo = ttk.Combobox(top, textvariable=self.selected, values=list(FUNCTIONS), state="readonly", width=32)
        self.combo.pack(side="left", padx=8)
        self.combo.bind("<<ComboboxSelected>>", self.on_select)
        self.run_btn = ttk.Button(top, text="Run ▶", command=self.run_selected)
        self.run_btn.pack(side="left")
        ttk.Button(top, text="Clear", command=self.clear_output).pack(side="left", padx=(8, 0))

        self.desc = ttk.Label(self, text="", foreground="gray", padding=(10, 0))
        self.desc.pack(fill="x")

        self.args_frame = ttk.LabelFrame(self, text="", padding=1)
        self.args_frame.pack(fill="x", padx=10, pady=(8, 0))
        self.args_frame.columnconfigure(1, weight=1)

        out_frame = ttk.Frame(self, padding=10)
        out_frame.pack(fill="both", expand=True)
        self.output = tk.Text(out_frame, wrap="word", state="disabled",
                              font=("Consolas", 10), bg="#f2f2f2", fg="#1e1e1e")
        scroll = ttk.Scrollbar(out_frame, command=self.output.yview)
        self.output.configure(yscrollcommand=scroll.set)
        self.output.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.output.tag_config("error", foreground="#c0392b")
        self.output.tag_config("info", foreground="#1f6fb2")
        for key, step in (("<Up>", -3), ("<Down>", 3), ("<k>", -3), ("<j>", 3)):  # Arrows and Vim-like keys
            self.bind(key, lambda e, step=step: self._scroll(e, step))
        self._setup_copy()

        self.status = tk.StringVar(value=" Ready")
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w",
                  padding=(6, 2)).pack(fill="x", side="bottom")
        if FUNCTIONS:
            self.combo.current(0)
            self.on_select()
        self.bind("<Return>", lambda e: self.run_selected())

    def _scroll(self, event, step):
        if isinstance(event.widget, (tk.Entry, ttk.Entry)) and event.keysym in ("j", "k"):
            return None  # Let j and k be typed into text fields
        self.output.yview_scroll(step, "units")
        return "break"

    # ---- copy and paste ----
    def _setup_copy(self):
        """Right-click menus: Copy / Copy All / Select All on the output, Cut / Copy / Paste on text fields.

        The output stays read-only (state "disabled"), which blocks typing but not selecting, so copying
        goes straight to the clipboard instead of through the widget's own (disabled) bindings.
        """
        self._output_menu = tk.Menu(self, tearoff=0)
        self._output_menu.add_command(label="Copy", command=self.copy_selection)
        self._output_menu.add_command(label="Copy All", command=self.copy_all)
        self._output_menu.add_separator()
        self._output_menu.add_command(label="Select All", command=self.select_all)
        self._bind_right_click(self.output, self._output_menu)
        self._entry_menu = tk.Menu(self, tearoff=0)
        for label in ("Cut", "Copy", "Paste"):
            self._entry_menu.add_command(label=label,
                                         command=lambda v=f"<<{label}>>": self._menu_widget.event_generate(v))
        # Clicking the output gives it keyboard focus, so Cmd/Ctrl+C and Cmd/Ctrl+A work there too
        self.output.bind("<Button-1>", lambda e: self.output.focus_set(), add="+")
        for modifier in ("Control", "Command"):
            self.output.bind(f"<{modifier}-c>", lambda e: self.copy_selection() or "break")
            self.output.bind(f"<{modifier}-a>", lambda e: self.select_all() or "break")

    def _bind_right_click(self, widget, menu):
        # Right button is Button-3, except on macOS with Tk 8.6 or older (Button-2). Control-click is a Mac right click.
        buttons = ("<Button-2>", "<Button-3>", "<Control-Button-1>") \
            if self.tk.call("tk", "windowingsystem") == "aqua" else ("<Button-3>",)
        for button in buttons:
            widget.bind(button, lambda e: self._show_menu(e, menu))

    def _show_menu(self, event, menu):
        self._menu_widget = event.widget
        if menu is self._output_menu:
            has_selection = bool(self.output.tag_ranges("sel"))
            menu.entryconfigure("Copy", state="normal" if has_selection else "disabled")
        else:
            event.widget.focus_set()
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()
        return "break"

    def copy_selection(self):
        if self.output.tag_ranges("sel"):
            self._to_clipboard(self.output.get("sel.first", "sel.last"))

    def copy_all(self):
        self._to_clipboard(self.output.get("1.0", "end-1c"))

    def select_all(self):
        self.output.tag_add("sel", "1.0", "end-1c")

    def _to_clipboard(self, text):
        self.clipboard_clear()
        self.clipboard_append(text)

    # ---- window persistence ----
    def _load_settings(self) -> dict:
        try:
            return json.loads(config.GUI_SETTINGS_FILE.read_text())
        except (OSError, ValueError):
            return {}

    def _restore_window(self):
        """Apply the saved size/position, falling back to the default."""
        saved = self._load_settings()
        m = re.fullmatch(r"(\d+)x(\d+)([+-]-?\d+)([+-]-?\d+)", saved.get("geometry", ""))
        if m:
            w, h = int(m[1]), int(m[2])
            x, y = int(m[3].replace("+", "", 1)), int(m[4].replace("+", "", 1))
            # Only reuse the position if the title bar is still reachable (a monitor may have been unplugged)
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
            vx, vy = self.winfo_vrootx(), self.winfo_vrooty()
            on_screen = (vx - w + 100 < x < vx + max(sw, self.winfo_vrootwidth()) - 100
                         and vy <= y < vy + max(sh, self.winfo_vrootheight()) - 50)
            self.geometry(f"{w}x{h}+{x}+{y}" if on_screen else f"{w}x{h}")
        else:
            self.geometry(DEFAULT_GEOMETRY)
        if saved.get("zoomed"):
            try:
                self.state("zoomed")
            except tk.TclError:
                pass  # "zoomed" isn't supported on every platform

    def _on_close(self):
        """Save size/position, then close."""
        zoomed = self.state() == "zoomed"
        data: dict[str, bool | str] = {"zoomed": zoomed}
        # When maximized, keep the last normal size so un-maximizing next time works
        data["geometry"] = self._load_settings().get("geometry", DEFAULT_GEOMETRY) if zoomed else self.geometry()
        try:
            config.GUI_SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            config.GUI_SETTINGS_FILE.write_text(json.dumps(data))
        except OSError:
            pass  # Never block closing the window
        self.destroy()

    # ---- argument form ----
    def on_select(self, _event=None):
        entry = FUNCTIONS[self.selected.get()]
        self.desc.config(text=entry["description"])
        self.build_arg_form(entry["func"], entry["choices"])

    def build_arg_form(self, func, choices):
        for child in self.args_frame.winfo_children():
            child.destroy()
        self.arg_widgets.clear()
        params = [p for p in inspect.signature(func).parameters.values()
                  if p.kind in (p.POSITIONAL_OR_KEYWORD, p.KEYWORD_ONLY)]
        if not params:
            ttk.Label(self.args_frame, text="This function takes no arguments.",
                      foreground="gray").grid(row=0, column=0, sticky="w")
            return
        for row, p in enumerate(params):
            has_default = p.default is not inspect.Parameter.empty
            ann = _annotation(p)
            type_name = getattr(ann, "__name__", "any") if ann is not inspect.Parameter.empty else "any"
            label = p.name.replace("_", " ") + ("" if has_default else " *")
            ttk.Label(self.args_frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 8), pady=2)
            if ann is bool:
                var = tk.BooleanVar(value=bool(p.default) if has_default else False)
                ttk.Checkbutton(self.args_frame, variable=var).grid(row=row, column=1, sticky="w", pady=2)
            elif p.name in choices:
                opts = [str(c) for c in choices[p.name]]
                var = tk.StringVar(value=str(p.default) if has_default else opts[0])
                ttk.Combobox(self.args_frame, textvariable=var, values=opts,
                             state="readonly").grid(row=row, column=1, sticky="ew", pady=2)
            else:
                var = tk.StringVar(value=repr(p.default) if has_default and ann in LITERAL_TYPES
                                   else (str(p.default) if has_default else ""))
                entry = ttk.Entry(self.args_frame, textvariable=var)
                entry.grid(row=row, column=1, sticky="ew", pady=2)
                self._bind_right_click(entry, self._entry_menu)
            ttk.Label(self.args_frame, text=type_name, foreground="gray").grid(row=row, column=2, sticky="w",
                                                                               padx=(8, 0))
            self.arg_widgets[p.name] = (p, var)

    def collect_args(self):
        """Read the form; returns kwargs or raises ValueError with a friendly message."""
        kwargs = {}
        for name, (param, var) in self.arg_widgets.items():
            if isinstance(var, tk.BooleanVar):
                kwargs[name] = var.get()
                continue
            try:
                kwargs[name] = convert_value(var.get().strip(), param)
            except ValueError as e:
                raise ValueError(f"'{name}' {e}") from None
        return kwargs

    # ---- output ----
    def append_output(self, text, tag=None):
        self.output.configure(state="normal")
        self.output.insert("end", text, tag)
        self.output.see("end")
        self.output.configure(state="disabled")

    def clear_output(self):
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")

    # ---- running ----
    def run_selected(self):
        name = self.selected.get()
        if not name:
            messagebox.showwarning("No selection", "Please choose a function first.")
            return
        if str(self.run_btn["state"]) == "disabled":
            return  # Already running
        try:
            kwargs = self.collect_args()
        except ValueError as e:
            messagebox.showerror("Invalid argument", str(e))
            return
        self.run_btn.state(["disabled"])
        self.combo.state(["disabled"])
        self.status.set(f" Running: {name}...")
        arg_text = ", ".join(f"{k}={v!r}" for k, v in kwargs.items())
        self.append_output(f"▶▶▶ {name}({arg_text})  [{datetime.now():%H:%M:%S}]\n", "info")
        threading.Thread(target=self._worker, args=(name, FUNCTIONS[name]["func"], kwargs), daemon=True).start()

    def _worker(self, name, func, kwargs):
        start = time.perf_counter()
        ok = False
        try:
            with contextlib.redirect_stdout(_LiveWriter(self)):
                func(**kwargs)
            ok = True
        except ValueError as err:  # Bad input: show the message, not a traceback
            self.after(0, self.append_output, f"\n{err}\n", "error")
        except BaseException:  # Includes SystemExit, so a failing analysis can never leave the GUI stuck
            self.after(0, self.append_output, traceback.format_exc(), "error")
        finally:
            self.after(0, self._finish, name, ok, time.perf_counter() - start)

    def _finish(self, name, ok, elapsed):
        self.run_btn.state(["!disabled"])
        self.combo.state(["!disabled", "readonly"])
        self.status.set(f"{' Finished' if ok else ' Failed'}: {name} ({elapsed:.2f}s)")


def main():
    CollegeBasketballApp().mainloop()


if __name__ == "__main__":
    main()
