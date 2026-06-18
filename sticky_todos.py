import json
import os
from datetime import date
import tkinter as tk
from tkinter import font as tkfont

# ─────────────────────────────────────────────
# WHERE TASKS ARE SAVED
# A file called tasks.json is created in the
# same folder as this script. Open it in any
# text editor to see your data.
# ─────────────────────────────────────────────
DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tasks.json")


def load_data():
    """Read tasks.json from disk. Returns {} if file doesn't exist yet."""
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, "r") as f:
            return json.load(f)
    return {}


def save_data(data):
    """Write the whole task dictionary back to tasks.json."""
    with open(DATA_FILE, "w") as f:
        json.dump(data, f, indent=2)


def get_today_tasks():
    """
    Returns today's task list.
    If there are unchecked tasks from PREVIOUS days,
    they get copied (rolled over) into today automatically.
    """
    data = load_data()
    today = str(date.today())          # e.g. "2026-06-09"

    # Find all dates that are older than today
    past_keys = sorted(k for k in data if k < today)

    rolled = []
    for key in past_keys:
        for task in data[key]:
            if not task["done"] and task["text"].strip():
                # Only roll over if not already in today's list
                already_exists = any(t["text"] == task["text"] for t in data.get(today, []))
                if not already_exists:
                    rolled.append({"text": task["text"], "done": False, "rolled": True})

    if today not in data:
        data[today] = []

    # Put rolled-over tasks at the TOP of today's list
    data[today] = rolled + data[today]
    save_data(data)
    return data[today], today, data


# ─────────────────────────────────────────────
# MAIN APP CLASS
# ─────────────────────────────────────────────
class StickyTodo:
    WIDTH  = 300    # window width in pixels
    BG     = "#FFF9C4"   # light sticky-note yellow
    BG_BAR = "#F9F04A"   # darker yellow for title bar
    TEXT   = "#3B3000"   # dark brown text
    MUTED  = "#A89A30"   # greyed-out done tasks
    ROLLED = "#B08000"   # colour for rolled-over tasks
    ACCENT = "#E6B800"   # hover / accent colour

    def __init__(self, root):
        self.root  = root
        self.tasks, self.today, self.data = get_today_tasks()
        self.vars  = []      # one tkinter BooleanVar per task (tracks checkbox state)
        self._dx   = 0       # used for dragging the window
        self._dy   = 0

        self._setup_window()
        self._build_ui()

    # ── Window: frameless, always-on-top, positioned top-right ───────────────
    def _setup_window(self):
        self.root.overrideredirect(True)       # removes the OS title bar
        self.root.attributes("-topmost", True) # always floats above other windows
        self.root.configure(bg=self.BG)

        # Place it in the top-right corner of the screen
        screen_w = self.root.winfo_screenwidth()
        x = screen_w - self.WIDTH - 20
        y = 40
        # geometry = "WIDTHxHEIGHT+X+Y"  ← the fix: added x400 for height
        self.root.geometry(f"{self.WIDTH}x400+{x}+{y}")

        # Enable dragging by clicking anywhere
        self.root.bind("<Button-1>",  self._drag_start)
        self.root.bind("<B1-Motion>", self._drag_move)

    # ── Build the visual UI ───────────────────────────────────────────────────
    def _build_ui(self):
        # --- Title bar (drag handle + close button) ---
        bar = tk.Frame(self.root, bg=self.BG_BAR, cursor="fleur")
        bar.pack(fill="x")
        bar.bind("<Button-1>",  self._drag_start)
        bar.bind("<B1-Motion>", self._drag_move)

        title_font = tkfont.Font(family="Georgia", size=11, weight="bold")
        tk.Label(bar, text=f"📋  {self.today}",
                 font=title_font, bg=self.BG_BAR, fg=self.TEXT,
                 padx=14, pady=6).pack(side="left")

        tk.Button(bar, text="✕", font=tkfont.Font(size=10),
                  bg=self.BG_BAR, fg=self.TEXT, relief="flat", bd=0,
                  padx=8, pady=4, activebackground=self.ACCENT,
                  command=self.root.destroy).pack(side="right")

        # --- Task list area ---
        self.task_frame = tk.Frame(self.root, bg=self.BG)
        self.task_frame.pack(fill="both", expand=True, padx=14, pady=(8, 4))
        self._render_tasks()

        # --- Divider line ---
        tk.Frame(self.root, height=1, bg=self.ACCENT).pack(fill="x", padx=14)

        # --- Input row at the bottom ---
        input_row = tk.Frame(self.root, bg=self.BG)
        input_row.pack(fill="x", padx=14, pady=6)

        self.entry = tk.Entry(input_row,
                              font=tkfont.Font(family="Georgia", size=10),
                              bg="#FFFDE7", fg=self.TEXT,
                              relief="flat", bd=0,
                              insertbackground=self.TEXT)
        self.entry.pack(side="left", fill="x", expand=True, ipady=4)
        self.entry.insert(0, "Add a task…")
        self.entry.bind("<FocusIn>",  self._clear_placeholder)
        self.entry.bind("<FocusOut>", self._restore_placeholder)
        self.entry.bind("<Return>",   self._add_task)   # Enter key adds task

        tk.Button(input_row, text="+",
                  font=tkfont.Font(size=13, weight="bold"),
                  bg=self.BG, fg=self.TEXT, relief="flat", bd=0,
                  activebackground=self.ACCENT,
                  command=self._add_task).pack(side="right")

    # ── Draw (or redraw) the task list ────────────────────────────────────────
    def _render_tasks(self):
        # Clear whatever was rendered before
        for widget in self.task_frame.winfo_children():
            widget.destroy()
        self.vars = []

        if not self.tasks:
            tk.Label(self.task_frame,
                     text="No tasks yet — type below and press Enter!",
                     font=tkfont.Font(family="Georgia", size=9, slant="italic"),
                     bg=self.BG, fg=self.MUTED,
                     wraplength=self.WIDTH - 30).pack(anchor="w", pady=4)
            return

        for i, task in enumerate(self.tasks):
            var = tk.BooleanVar(value=task["done"])
            self.vars.append(var)

            row = tk.Frame(self.task_frame, bg=self.BG)
            row.pack(fill="x", pady=2)

            # Checkbox
            tk.Checkbutton(row, variable=var, bg=self.BG,
                           activebackground=self.BG,
                           selectcolor=self.BG_BAR,
                           command=lambda idx=i: self._toggle(idx)
                           ).pack(side="left")

            # Pick colour: done=grey, rolled=brown, normal=dark
            if task["done"]:
                color = self.MUTED
            elif task.get("rolled"):
                color = self.ROLLED
            else:
                color = self.TEXT

            # Label text — prepend ↩ if it was rolled over from a past day
            label_text = ("↩ " if task.get("rolled") and not task["done"] else "") + task["text"]

            tk.Label(row, text=label_text,
                     font=tkfont.Font(family="Georgia", size=10,
                                      overstrike=task["done"]),
                     bg=self.BG, fg=color,
                     wraplength=self.WIDTH - 70,
                     justify="left", anchor="w"
                     ).pack(side="left", fill="x", expand=True)

            # Delete button
            tk.Button(row, text="×",
                      font=tkfont.Font(size=9),
                      bg=self.BG, fg=self.MUTED, relief="flat", bd=0,
                      activebackground=self.ACCENT,
                      command=lambda idx=i: self._delete(idx)
                      ).pack(side="right")

    # ── Task actions ──────────────────────────────────────────────────────────
    def _toggle(self, idx):
        """Called when a checkbox is clicked."""
        self.tasks[idx]["done"] = self.vars[idx].get()
        self._save_and_refresh()

    def _add_task(self, event=None):
        """Called when Enter is pressed or + is clicked."""
        text = self.entry.get().strip()
        if not text or text == "Add a task…":
            return
        self.tasks.append({"text": text, "done": False, "rolled": False})
        self.entry.delete(0, "end")
        self._save_and_refresh()

    def _delete(self, idx):
        """Remove a task by index."""
        self.tasks.pop(idx)
        self._save_and_refresh()

    def _save_and_refresh(self):
        """Persist to disk, then redraw the list."""
        self.data[self.today] = self.tasks
        save_data(self.data)
        self._render_tasks()

    # ── Placeholder text helpers ──────────────────────────────────────────────
    def _clear_placeholder(self, event):
        if self.entry.get() == "Add a task…":
            self.entry.delete(0, "end")

    def _restore_placeholder(self, event):
        if not self.entry.get():
            self.entry.insert(0, "Add a task…")

    # ── Window drag ───────────────────────────────────────────────────────────
    def _drag_start(self, event):
        self._dx = event.x_root - self.root.winfo_x()
        self._dy = event.y_root - self.root.winfo_y()

    def _drag_move(self, event):
        x = event.x_root - self._dx
        y = event.y_root - self._dy
        self.root.geometry(f"+{x}+{y}")


# ─────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    root.title("Sticky TODO")
    StickyTodo(root)
    root.mainloop()
