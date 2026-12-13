"""Tema de escritorio compartido, sin dependencias fuera de Tkinter."""

from tkinter import font, ttk


COLORS = {
    "background": "#0F172A", "panel": "#1E293B", "surface": "#172033",
    "border": "#334155", "primary": "#2563EB", "hover": "#3B82F6",
    "button": "#273449", "text": "#F1F5F9", "muted": "#94A3B8",
    "success": "#86EFAC", "warning": "#FCD34D", "error": "#FCA5A5",
    "selection": "#1D4ED8", "disabled": "#64748B",
}


def apply_theme(root):
    """Usa clam para que los colores ttk funcionen también en Windows."""
    c = COLORS
    families = set(font.families(root))
    family = next((name for name in ("Segoe UI", "DejaVu Sans", "Arial") if name in families),
                  font.nametofont("TkDefaultFont").actual("family"))
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        font.nametofont(name).configure(family=family, size=10)
    root.configure(background=c["background"])

    # Las ventanas de simpledialog conservan su implementación y sus bindings.
    for pattern, value in {
        "*background": c["background"], "*foreground": c["text"],
        "*Label.font": "TkDefaultFont", "*Button.font": "TkDefaultFont",
        "*Entry.font": "TkTextFont", "*Listbox.font": "TkTextFont",
        "*selectBackground": c["selection"],
        "*selectForeground": c["text"], "*insertBackground": c["text"],
        "*Entry.background": c["surface"], "*Entry.relief": "flat",
        "*Entry.highlightThickness": 1, "*Entry.highlightBackground": c["border"],
        "*Entry.highlightColor": c["hover"], "*Button.background": c["button"],
        "*Button.activeBackground": c["primary"], "*Button.activeForeground": c["text"],
        "*Button.relief": "flat", "*Button.borderWidth": 0,
        "*Button.padX": 12, "*Button.padY": 7,
        "*Listbox.background": c["surface"], "*Listbox.foreground": c["text"],
        "*Listbox.selectBackground": c["selection"], "*Listbox.selectForeground": c["text"],
    }.items():
        root.option_add(pattern, value)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=c["background"], foreground=c["text"],
                    font="TkDefaultFont", bordercolor=c["border"],
                    lightcolor=c["border"], darkcolor=c["border"], troughcolor=c["background"])
    style.configure("TFrame", background=c["background"])
    style.configure("Panel.TFrame", background=c["panel"])
    style.configure("TLabel", background=c["background"], foreground=c["text"])
    style.configure("Title.TLabel", font=(family, 23, "bold"))
    style.configure("DialogTitle.TLabel", font=(family, 12, "bold"))
    style.configure("Muted.TLabel", foreground=c["muted"])
    style.configure("Panel.TLabel", background=c["panel"])
    style.configure("Section.TLabel", background=c["panel"], font=(family, 12, "bold"))
    style.configure("Hint.TLabel", background=c["panel"], foreground=c["muted"], font=(family, 9))
    style.configure("TButton", background=c["button"], padding=(12, 9), borderwidth=1,
                    relief="flat", focuscolor=c["hover"], focusthickness=1)
    style.map("TButton", background=[("disabled", c["surface"]), ("pressed", c["border"]),
                                      ("active", c["border"])],
              foreground=[("disabled", c["disabled"])],
              bordercolor=[("focus", c["hover"])])
    for name, normal, active, foreground in (
        ("Primary", c["primary"], c["hover"], c["text"]),
        ("Success", "#166534", "#15803D", c["text"]),
        ("Danger", c["surface"], "#7F1D1D", c["error"]),
    ):
        style.configure(f"{name}.TButton", background=normal, foreground=foreground)
        style.map(f"{name}.TButton", background=[("disabled", c["surface"]),
                    ("pressed", active), ("active", active)],
                  foreground=[("disabled", c["disabled"])])
    style.configure("Treeview", background=c["surface"], fieldbackground=c["surface"],
                    foreground=c["text"], rowheight=font.nametofont("TkDefaultFont").metrics("linespace") + 16,
                    borderwidth=0, relief="flat")
    style.map("Treeview", background=[("selected", c["selection"])],
              foreground=[("selected", "#FFFFFF")])
    style.configure("Treeview.Heading", background=c["button"], foreground=c["muted"],
                    font=(family, 10, "bold"), padding=(10, 10), relief="flat")
    style.map("Treeview.Heading", background=[("active", c["border"])])
    style.configure("TScrollbar", background=c["border"], arrowcolor=c["muted"],
                    borderwidth=0, arrowsize=14)
    style.map("TScrollbar", background=[("active", c["disabled"]), ("pressed", c["muted"])])
    style.configure("TPanedwindow", background=c["background"], sashwidth=8)
    style.configure("TCombobox", fieldbackground=c["surface"], background=c["button"],
                    foreground=c["text"], arrowcolor=c["text"], padding=8)
    style.map("TCombobox", fieldbackground=[("readonly", c["surface"])],
              foreground=[("readonly", c["text"])], selectbackground=[("readonly", c["surface"])],
              selectforeground=[("readonly", c["text"])], bordercolor=[("focus", c["hover"])])
    return family


def row_tags(item, index):
    """El color acompaña al estado escrito, sin sustituirlo."""
    tags = ["even" if index % 2 == 0 else "odd"]
    if item:
        if item.get("error"):
            tags.append("error")
        elif item.get("duplicate") and item.get("duplicate_review_status") == "Pendiente":
            tags.append("warning")
        elif item.get("review_status") == "Confirmado":
            tags.append("success")
    return tuple(tags)
