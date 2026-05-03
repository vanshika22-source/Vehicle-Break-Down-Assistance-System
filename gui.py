"""
gui.py
======
Tkinter GUI for Vehicle Break-Down Assistance.
Place this file next to the `vba/` package folder and run:

    python gui.py

Dependencies (same as the CLI):
    pip install tabulate matplotlib
"""

from __future__ import annotations
import sys, os, tkinter as tk
from tkinter import ttk, messagebox

# Make sure `vba` package is importable when running from this file's directory
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from vba.database import init_db
from vba.admin    import Admin
from vba.mechanic import Mechanic
from vba.user     import User
from vba.utils    import ISSUE_TYPES, ValidationError
from vba.reports  import (
    assistance_report_table,
    requests_per_mechanic_chart,
    system_flowchart,
)

# ─────────────────────────────────────────────────────────────────
#  Design tokens
# ─────────────────────────────────────────────────────────────────
BG       = "#0D0F18"
SURFACE  = "#161926"
SURF2    = "#1E2235"
SURF3    = "#252A42"
BORDER   = "#2C3154"
ACCENT   = "#4F7CFF"   # blue  – Admin
VIOLET   = "#8B6FFA"   # violet – Mechanic
GREEN    = "#2DD4A0"   # teal-green – User
AMBER    = "#F5A623"   # amber – Reports
DANGER   = "#F26464"
TEXT     = "#DDE2F5"
MUTED    = "#5C6480"
MONO     = "Consolas"

# ─────────────────────────────────────────────────────────────────
#  City → (latitude, longitude) lookup
# ─────────────────────────────────────────────────────────────────
CITIES: dict[str, tuple[float, float]] = {
    # Madhya Pradesh
    "Jabalpur, MP"        : (23.1815,  79.9864),
    "Bhopal, MP"          : (23.2599,  77.4126),
    "Indore, MP"          : (22.7196,  75.8577),
    "Gwalior, MP"         : (26.2183,  78.1828),
    "Ujjain, MP"          : (23.1793,  75.7849),
    "Sagar, MP"           : (23.8388,  78.7378),
    "Rewa, MP"            : (24.5362,  81.2974),
    "Satna, MP"           : (24.5694,  80.8322),
    # North India
    "New Delhi"           : (28.6139,  77.2090),
    "Noida, UP"           : (28.5355,  77.3910),
    "Gurgaon, HR"         : (28.4595,  77.0266),
    "Agra, UP"            : (27.1767,  78.0081),
    "Lucknow, UP"         : (26.8467,  80.9462),
    "Kanpur, UP"          : (26.4499,  80.3319),
    "Varanasi, UP"        : (25.3176,  82.9739),
    "Jaipur, RJ"          : (26.9124,  75.7873),
    "Jodhpur, RJ"         : (26.2389,  73.0243),
    "Chandigarh"          : (30.7333,  76.7794),
    "Amritsar, PB"        : (31.6340,  74.8723),
    "Ludhiana, PB"        : (30.9010,  75.8573),
    "Dehradun, UK"        : (30.3165,  78.0322),
    # West India
    "Mumbai, MH"          : (19.0760,  72.8777),
    "Pune, MH"            : (18.5204,  73.8567),
    "Nagpur, MH"          : (21.1458,  79.0882),
    "Nashik, MH"          : (19.9975,  73.7898),
    "Aurangabad, MH"      : (19.8762,  75.3433),
    "Ahmedabad, GJ"       : (23.0225,  72.5714),
    "Surat, GJ"           : (21.1702,  72.8311),
    "Vadodara, GJ"        : (22.3072,  73.1812),
    "Rajkot, GJ"          : (22.3039,  70.8022),
    # South India
    "Bangalore, KA"       : (12.9716,  77.5946),
    "Mysore, KA"          : (12.2958,  76.6394),
    "Mangalore, KA"       : (12.8698,  74.8431),
    "Hyderabad, TS"       : (17.3850,  78.4867),
    "Chennai, TN"         : (13.0827,  80.2707),
    "Coimbatore, TN"      : (11.0168,  76.9558),
    "Madurai, TN"         : ( 9.9252,  78.1198),
    "Thiruvananthapuram"  : ( 8.5241,  76.9366),
    "Kochi, KL"           : ( 9.9312,  76.2673),
    "Kozhikode, KL"       : (11.2588,  75.7804),
    "Visakhapatnam, AP"   : (17.6868,  83.2185),
    # East India
    "Kolkata, WB"         : (22.5726,  88.3639),
    "Bhubaneswar, OD"     : (20.2961,  85.8245),
    "Patna, BR"           : (25.5941,  85.1376),
    "Ranchi, JH"          : (23.3441,  85.3096),
    "Guwahati, AS"        : (26.1445,  91.7362),
    # International
    "London, UK"          : (51.5074,  -0.1278),
    "Dubai, UAE"          : (25.2048,  55.2708),
    "Singapore"           : ( 1.3521, 103.8198),
    "New York, USA"       : (40.7128, -74.0060),
    "Sydney, AUS"         : (-33.8688, 151.2093),
}
CITY_NAMES = sorted(CITIES.keys())

# ─────────────────────────────────────────────────────────────────
#  ttk style factory
# ─────────────────────────────────────────────────────────────────
def _build_styles(root: tk.Tk) -> None:
    s = ttk.Style(root)
    s.theme_use("clam")

    s.configure(".",
                background=BG, foreground=TEXT,
                font=(MONO, 10), borderwidth=0, relief="flat",
                troughcolor=SURFACE)

    # Frames
    for name, bg in [("TFrame", BG), ("S.TFrame", SURFACE),
                     ("S2.TFrame", SURF2), ("S3.TFrame", SURF3)]:
        s.configure(name, background=bg)

    # LabelFrame
    s.configure("TLabelframe",
                background=SURFACE, foreground=ACCENT,
                bordercolor=BORDER, relief="groove", padding=12,
                font=(MONO, 10, "bold"))
    s.configure("TLabelframe.Label",
                background=SURFACE, foreground=ACCENT,
                font=(MONO, 10, "bold"))

    # Labels
    for style, bg, fg, font in [
        ("TLabel",       BG,      TEXT,  (MONO, 10)),
        ("S.TLabel",     SURFACE, TEXT,  (MONO, 10)),
        ("S2.TLabel",    SURF2,   TEXT,  (MONO, 10)),
        ("Muted.TLabel", BG,      MUTED, (MONO, 9)),
        ("SMuted.TLabel",SURFACE, MUTED, (MONO, 9)),
        ("H1.TLabel",    BG,      TEXT,  (MONO, 20, "bold")),
        ("H2.TLabel",    BG,      TEXT,  (MONO, 13, "bold")),
        ("H2S.TLabel",   SURFACE, TEXT,  (MONO, 13, "bold")),
        ("Acc.TLabel",   BG,      ACCENT,(MONO, 9, "bold")),
        ("AccS.TLabel",  SURFACE, ACCENT,(MONO, 9, "bold")),
    ]:
        s.configure(style, background=bg, foreground=fg, font=font)

    # Buttons
    _btn(s, "TButton",       SURF3,  TEXT,   BORDER)
    _btn(s, "Acc.TButton",   ACCENT, "#fff", "#3A6CF0")
    _btn(s, "Vio.TButton",   VIOLET, "#fff", "#7055E0")
    _btn(s, "Grn.TButton",   GREEN,  "#061A12", "#22B88A")
    _btn(s, "Amb.TButton",   AMBER,  "#1A0F00", "#D99020")
    _btn(s, "Dng.TButton",   DANGER, "#fff", "#D44040")
    _btn(s, "Ghost.TButton", BG,     MUTED,  BG, hover_bg=SURFACE)

    # Entry
    s.configure("TEntry",
                fieldbackground=SURF2, foreground=TEXT,
                insertcolor=ACCENT, bordercolor=BORDER,
                lightcolor=BORDER, darkcolor=BORDER,
                font=(MONO, 10), padding=7)
    s.map("TEntry",
          bordercolor=[("focus", ACCENT)],
          fieldbackground=[("focus", SURF3)])

    # Combobox
    s.configure("TCombobox",
                fieldbackground=SURF2, foreground=TEXT,
                background=SURF2, arrowcolor=ACCENT,
                bordercolor=BORDER, font=(MONO, 10), padding=7)
    s.map("TCombobox",
          fieldbackground=[("readonly", SURF2)],
          foreground=[("readonly", TEXT)],
          bordercolor=[("focus", ACCENT)])

    # Treeview
    s.configure("Treeview",
                background=SURFACE, foreground=TEXT,
                fieldbackground=SURFACE, rowheight=26,
                borderwidth=0, font=(MONO, 9))
    s.configure("Treeview.Heading",
                background=SURF2, foreground=ACCENT,
                font=(MONO, 9, "bold"), relief="flat", padding=6)
    s.map("Treeview",
          background=[("selected", ACCENT)],
          foreground=[("selected", "#fff")])

    # Checkbutton / Spinbox
    s.configure("TCheckbutton",
                background=SURFACE, foreground=TEXT, font=(MONO, 10),
                indicatorcolor=SURF2)
    s.map("TCheckbutton",
          indicatorcolor=[("selected", ACCENT)])
    s.configure("TSpinbox",
                fieldbackground=SURF2, foreground=TEXT,
                arrowcolor=ACCENT, bordercolor=BORDER,
                font=(MONO, 10), padding=6)

    # Scrollbar
    s.configure("TScrollbar",
                background=SURF2, troughcolor=SURFACE,
                arrowcolor=MUTED, borderwidth=0)


def _btn(s, name, bg, fg, active_bg, hover_bg=None):
    s.configure(name,
                background=bg, foreground=fg,
                font=(MONO, 10, "bold"), padding=(14, 8),
                relief="flat", borderwidth=0)
    s.map(name,
          background=[("active", hover_bg or active_bg),
                      ("pressed", active_bg)],
          foreground=[("active", fg)])


# ─────────────────────────────────────────────────────────────────
#  Reusable widgets
# ─────────────────────────────────────────────────────────────────
def _sep(parent, color=BORDER) -> tk.Frame:
    f = tk.Frame(parent, height=1, bg=color)
    return f


def _tree(parent, cols: list[tuple[str, int]], height=10):
    """Treeview + vertical scrollbar, packed into a wrapper frame."""
    wrap = ttk.Frame(parent, style="S.TFrame")
    vsb  = ttk.Scrollbar(wrap, orient="vertical")
    tv   = ttk.Treeview(wrap, columns=[c for c, _ in cols],
                        show="headings", height=height,
                        yscrollcommand=vsb.set)
    vsb.configure(command=tv.yview)
    for col, w in cols:
        tv.heading(col, text=col.upper())
        tv.column(col, width=w, anchor="w", minwidth=30)
    tv.pack(side="left", fill="both", expand=True)
    vsb.pack(side="right", fill="y")
    return tv, wrap


def _form_entry(parent, label: str, var, row: int,
                show="", width=28, bg=SURFACE):
    tk.Label(parent, text=label, bg=bg, fg=MUTED,
             font=(MONO, 9)).grid(row=row, column=0,
                                  sticky="w", pady=5, padx=(0, 12))
    e = ttk.Entry(parent, textvariable=var, width=width, show=show)
    e.grid(row=row, column=1, sticky="ew", pady=5)
    return e


def _card(parent, padx=18, pady=14) -> tk.Frame:
    outer = tk.Frame(parent, bg=SURFACE,
                     highlightbackground=BORDER, highlightthickness=1)
    inner = tk.Frame(outer, bg=SURFACE)
    inner.pack(fill="both", expand=True, padx=padx, pady=pady)
    return inner, outer


def _accent_strip(parent, color: str) -> tk.Frame:
    f = tk.Frame(parent, width=5, bg=color)
    f.pack(side="left", fill="y")
    return f


def _city_picker(parent, label: str, row: int,
                 lat_var: tk.StringVar, lon_var: tk.StringVar,
                 bg=SURFACE, col_offset: int = 0) -> ttk.Combobox:
    """
    Searchable city combobox that auto-fills lat_var / lon_var on selection.
    Shows a small coordinate hint label next to the dropdown.
    """
    tk.Label(parent, text=label, bg=bg, fg=MUTED,
             font=(MONO, 9)).grid(row=row, column=col_offset,
                                  sticky="w", pady=5, padx=(0, 10))

    city_var = tk.StringVar()
    combo = ttk.Combobox(parent, textvariable=city_var,
                         values=CITY_NAMES, state="readonly", width=26)
    combo.grid(row=row, column=col_offset + 1, sticky="ew", pady=5, padx=(0, 10))

    coord_lbl = tk.Label(parent, text="pick a city → coords auto-filled",
                         bg=bg, fg=MUTED, font=(MONO, 8))
    coord_lbl.grid(row=row, column=col_offset + 2, sticky="w", pady=5)

    def _on_select(event=None):
        city = city_var.get()
        if city in CITIES:
            lat, lon = CITIES[city]
            lat_var.set(str(lat))
            lon_var.set(str(lon))
            coord_lbl.configure(text=f"✓  ({lat},  {lon})", fg=GREEN)

    combo.bind("<<ComboboxSelected>>", _on_select)
    return combo


# ─────────────────────────────────────────────────────────────────
#  Main Application
# ─────────────────────────────────────────────────────────────────
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("BREAKDOWN – Vehicle Assistance")
        self.geometry("980x620")
        self.minsize(880, 540)
        self.configure(bg=BG)

        _build_styles(self)

        # Fix combobox dropdown colours
        self.option_add("*TCombobox*Listbox.background",      SURF2)
        self.option_add("*TCombobox*Listbox.foreground",      TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.font",            f"{MONO} 10")

        init_db()

        # Persistent coloured left strip
        self._strip = tk.Frame(self, width=5, bg=ACCENT)
        self._strip.pack(side="left", fill="y")

        self._body = ttk.Frame(self, style="TFrame", padding=(24, 20, 24, 20))
        self._body.pack(side="left", fill="both", expand=True)

        self._current_user = None
        self._show_home()

    # ── helpers ───────────────────────────────────────────────────
    def _clear(self):
        for w in self._body.winfo_children():
            w.destroy()

    def _header(self, title: str, subtitle: str = "",
                back_cmd=None, accent=ACCENT) -> ttk.Frame:
        row = ttk.Frame(self._body)
        row.pack(fill="x", pady=(0, 4))
        tk.Label(row, text=title, bg=BG, fg=TEXT,
                 font=(MONO, 18, "bold")).pack(side="left")
        if back_cmd:
            ttk.Button(row, text="← Back",
                       style="Ghost.TButton",
                       command=back_cmd).pack(side="right")
        if subtitle:
            tk.Label(self._body, text=subtitle,
                     bg=BG, fg=MUTED, font=(MONO, 10)).pack(anchor="w")
        _sep(self._body).pack(fill="x", pady=(10, 16))
        return row

    # ══════════════════════════════════════════════════════════════
    #  HOME
    # ══════════════════════════════════════════════════════════════
    def _show_home(self):
        self._clear()
        self._strip.configure(bg=ACCENT)

        tk.Label(self._body, text="BREAKDOWN",
                 bg=BG, fg=TEXT, font=(MONO, 28, "bold")).pack(anchor="w")
        tk.Label(self._body,
                 text="Vehicle Break-Down Assistance Platform",
                 bg=BG, fg=MUTED, font=(MONO, 11)).pack(anchor="w", pady=(2, 0))
        _sep(self._body).pack(fill="x", pady=16)
        tk.Label(self._body, text="Select a module",
                 bg=BG, fg=MUTED, font=(MONO, 9)).pack(anchor="w", pady=(0, 14))

        tiles = ttk.Frame(self._body)
        tiles.pack(anchor="w")

        modules = [
            ("⚙  Admin",     "Manage mechanics\n& assignments", ACCENT,  self._show_admin_login),
            ("🔧  Mechanic", "Accept requests\n& update status", VIOLET, self._show_mechanic_login),
            ("📍  User",     "Raise breakdown\nrequests",        GREEN,  self._show_user_portal),
            ("📊  Reports",  "Charts & statistics",              AMBER,  self._show_reports),
        ]
        for i, (label, sub, color, cmd) in enumerate(modules):
            self._tile(tiles, label, sub, color, cmd).grid(
                row=0, column=i, padx=(0, 14))

    def _tile(self, parent, label, sub, color, cmd) -> tk.Frame:
        card = tk.Frame(parent, bg=SURFACE, width=185, height=130,
                        highlightbackground=BORDER, highlightthickness=1,
                        cursor="hand2")
        card.pack_propagate(False)

        accent_bar = tk.Frame(card, height=3, bg=color)
        accent_bar.pack(fill="x", side="top")

        tk.Label(card, text=label, bg=SURFACE, fg=TEXT,
                 font=(MONO, 11, "bold")).pack(pady=(14, 4))
        tk.Label(card, text=sub, bg=SURFACE, fg=MUTED,
                 font=(MONO, 8), justify="center").pack()

        def _enter(e):
            card.configure(highlightbackground=color)
        def _leave(e):
            card.configure(highlightbackground=BORDER)

        for w in [card, accent_bar] + list(card.winfo_children()):
            w.bind("<Button-1>", lambda e, c=cmd: c())
            w.bind("<Enter>", _enter)
            w.bind("<Leave>", _leave)
        return card

    # ══════════════════════════════════════════════════════════════
    #  ADMIN
    # ══════════════════════════════════════════════════════════════
    def _show_admin_login(self):
        self._clear()
        self._strip.configure(bg=ACCENT)
        self._header("Admin Login", "Authenticate with admin credentials",
                     back_cmd=self._show_home)

        inner, outer = _card(self._body)
        outer.pack(anchor="w")
        inner.columnconfigure(1, weight=1)

        u = tk.StringVar(value="admin")
        p = tk.StringVar()
        _form_entry(inner, "Username", u, 0)
        _form_entry(inner, "Password", p, 1, show="*")
        tk.Label(inner, text="Default: admin / admin123",
                 bg=SURFACE, fg=MUTED, font=(MONO, 8)
                 ).grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))

        def _login():
            try:
                admin = Admin.login(u.get(), p.get())
                self._show_admin_dashboard(admin)
            except ValidationError as e:
                messagebox.showerror("Login failed", str(e))

        btn_row = tk.Frame(inner, bg=SURFACE)
        btn_row.grid(row=3, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(btn_row, text="Login →",
                   style="Acc.TButton", command=_login).pack(side="right")

    def _show_admin_dashboard(self, admin: Admin):
        self._clear()
        self._strip.configure(bg=ACCENT)
        self._header(f"Admin  ·  {admin.username}",
                     "Manage mechanics and requests",
                     back_cmd=self._show_home)

        panes = ttk.PanedWindow(self._body, orient="horizontal")
        panes.pack(fill="both", expand=True)

        left  = tk.Frame(panes, bg=SURFACE, padx=14, pady=12)
        right = tk.Frame(panes, bg=SURFACE, padx=14, pady=12)
        panes.add(left,  weight=1)
        panes.add(right, weight=2)

        # ── LEFT: mechanic list + add form ────────────────────────
        tk.Label(left, text="MECHANICS", bg=SURFACE, fg=ACCENT,
                 font=(MONO, 8, "bold")).pack(anchor="w", pady=(0, 6))

        mech_tv, mwrap = _tree(left,
            [("id",50),("name",130),("phone",115),("avail",55)], height=6)
        mwrap.pack(fill="x", pady=(0, 10))

        def _refresh_mechs():
            mech_tv.delete(*mech_tv.get_children())
            for m in admin.list_mechanics():
                mech_tv.insert("", "end",
                    values=(m["id"], m["name"], m["phone"],
                            "✓" if m["available"] else "✗"))

        _refresh_mechs()

        tk.Label(left, text="ADD MECHANIC", bg=SURFACE, fg=VIOLET,
                 font=(MONO, 8, "bold")).pack(anchor="w", pady=(4, 6))

        nv = tk.StringVar(); phv = tk.StringVar()
        pwv = tk.StringVar(); lav = tk.StringVar(); lov = tk.StringVar()

        mf = tk.Frame(left, bg=SURFACE)
        mf.pack(fill="x")
        mf.columnconfigure(1, weight=1)
        mf.columnconfigure(2, weight=1)
        for i, (lab, var, sh) in enumerate([
            ("Name",     nv,  ""),
            ("Phone",    phv, ""),
            ("Password", pwv, "*"),
        ]):
            tk.Label(mf, text=lab, bg=SURFACE, fg=MUTED,
                     font=(MONO, 9)).grid(row=i, column=0, sticky="w",
                                          pady=3, padx=(0, 10))
            ttk.Entry(mf, textvariable=var, width=18, show=sh
                      ).grid(row=i, column=1, columnspan=2, sticky="ew", pady=3)
        # City dropdown replaces manual lat/lon
        _city_picker(mf, "Location", 3, lav, lov, bg=SURFACE)

        def _add_mech():
            try:
                admin.add_mechanic(nv.get(), phv.get(), pwv.get(),
                                   float(lav.get()), float(lov.get()))
                _refresh_mechs()
                for v in (nv, phv, pwv, lav, lov):
                    v.set("")
                messagebox.showinfo("Success", "Mechanic added.")
            except Exception as e:
                messagebox.showerror("Error", str(e))

        def _del_mech():
            sel = mech_tv.selection()
            if not sel:
                messagebox.showwarning("Select", "Select a mechanic first.")
                return
            mid = int(mech_tv.item(sel[0], "values")[0])
            if messagebox.askyesno("Confirm", f"Delete mechanic id={mid}?"):
                try:
                    admin.delete_mechanic(mid)
                    _refresh_mechs()
                except Exception as e:
                    messagebox.showerror("Error", str(e))

        mb = tk.Frame(left, bg=SURFACE)
        mb.pack(anchor="w", pady=(8, 0))
        ttk.Button(mb, text="+ Add",    style="Acc.TButton",
                   command=_add_mech).pack(side="left", padx=(0, 8))
        ttk.Button(mb, text="✕ Delete", style="Dng.TButton",
                   command=_del_mech).pack(side="left")

        # ── RIGHT: requests ───────────────────────────────────────
        tk.Label(right, text="REQUESTS", bg=SURFACE, fg=ACCENT,
                 font=(MONO, 8, "bold")).pack(anchor="w", pady=(0, 6))

        req_tv, rwrap = _tree(right,
            [("id",50),("user",115),("issue",135),("status",100)], height=16)
        rwrap.pack(fill="both", expand=True, pady=(0, 8))

        def _refresh_reqs():
            req_tv.delete(*req_tv.get_children())
            for r in admin.view_requests():
                req_tv.insert("", "end",
                    values=(r["id"], r["username"],
                            r["issue_type"], r["status"]))

        _refresh_reqs()

        def _assign():
            sel = req_tv.selection()
            if not sel:
                messagebox.showwarning("Select", "Select a request first.")
                return
            rid = int(req_tv.item(sel[0], "values")[0])
            try:
                a = admin.assign_nearest(rid)
                _refresh_reqs()
                _refresh_mechs()
                messagebox.showinfo("Assigned",
                    f"→ {a.name}  ({a.phone})\n"
                    f"Distance: {a.distance_km:.2f} km")
            except Exception as e:
                messagebox.showerror("Error", str(e))

        rb = tk.Frame(right, bg=SURFACE)
        rb.pack(anchor="w")
        ttk.Button(rb, text="Refresh",
                   command=lambda: (_refresh_mechs(), _refresh_reqs())
                   ).pack(side="left", padx=(0, 8))
        ttk.Button(rb, text="Assign Nearest →",
                   style="Acc.TButton", command=_assign).pack(side="left")

    # ══════════════════════════════════════════════════════════════
    #  MECHANIC
    # ══════════════════════════════════════════════════════════════
    def _show_mechanic_login(self):
        self._clear()
        self._strip.configure(bg=VIOLET)
        self._header("Mechanic Login", "Sign in with your phone number",
                     back_cmd=self._show_home)

        inner, outer = _card(self._body)
        outer.pack(anchor="w")
        inner.columnconfigure(1, weight=1)

        ph = tk.StringVar(); pw = tk.StringVar()
        _form_entry(inner, "Phone",    ph, 0)
        _form_entry(inner, "Password", pw, 1, show="*")

        def _login():
            try:
                mech = Mechanic.login(ph.get(), pw.get())
                self._show_mechanic_dashboard(mech)
            except ValidationError as e:
                messagebox.showerror("Login failed", str(e))

        btn_row = tk.Frame(inner, bg=SURFACE)
        btn_row.grid(row=2, column=0, columnspan=2, sticky="e", pady=(16, 0))
        ttk.Button(btn_row, text="Login →",
                   style="Vio.TButton", command=_login).pack(side="right")

    def _show_mechanic_dashboard(self, mech: Mechanic):
        self._clear()
        self._strip.configure(bg=VIOLET)
        mech.refresh()
        self._header(f"Mechanic  ·  {mech.profile.name}",
                     f"Phone: {mech.profile.phone}",
                     back_cmd=self._show_home)

        # Status bar
        sbar = tk.Frame(self._body, bg=SURFACE,
                        highlightbackground=BORDER, highlightthickness=1)
        sbar.pack(fill="x", pady=(0, 14))
        inner_bar = tk.Frame(sbar, bg=SURFACE)
        inner_bar.pack(fill="x", padx=16, pady=10)

        avail_var = tk.BooleanVar(value=mech.profile.available)

        def _toggle():
            try:
                mech.set_availability(avail_var.get())
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Checkbutton(inner_bar, text="Available for jobs",
                        variable=avail_var, command=_toggle,
                        style="TCheckbutton").pack(side="left")

        tk.Frame(inner_bar, bg=BORDER, width=1, height=22).pack(
            side="left", padx=14)

        lat_v = tk.StringVar(value=str(mech.profile.latitude))
        lon_v = tk.StringVar(value=str(mech.profile.longitude))

        # City dropdown
        tk.Label(inner_bar, text="City", bg=SURFACE, fg=MUTED,
                 font=(MONO, 9)).pack(side="left", padx=(0, 6))
        city_var = tk.StringVar()
        city_cb  = ttk.Combobox(inner_bar, textvariable=city_var,
                                 values=CITY_NAMES, state="readonly", width=22)
        city_cb.pack(side="left", padx=(0, 8))

        coord_hint = tk.Label(inner_bar, text="", bg=SURFACE, fg=GREEN,
                              font=(MONO, 8))
        coord_hint.pack(side="left", padx=(0, 10))

        def _city_chosen(event=None):
            city = city_var.get()
            if city in CITIES:
                lat, lon = CITIES[city]
                lat_v.set(str(lat)); lon_v.set(str(lon))
                coord_hint.configure(text=f"✓ ({lat}, {lon})")

        city_cb.bind("<<ComboboxSelected>>", _city_chosen)

        def _update_loc():
            try:
                mech.update_location(float(lat_v.get()), float(lon_v.get()))
                messagebox.showinfo("Updated", "Location updated.")
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(inner_bar, text="Update Location",
                   style="Vio.TButton", command=_update_loc
                   ).pack(side="left")

        # Requests table
        tk.Label(self._body, text="MY ASSIGNED REQUESTS",
                 bg=BG, fg=VIOLET, font=(MONO, 8, "bold")).pack(
            anchor="w", pady=(0, 6))

        tv, wrap = _tree(self._body,
            [("id",50),("user",120),("issue",140),("status",115)], height=12)
        wrap.pack(fill="both", expand=True, pady=(0, 8))

        def _refresh():
            mech.refresh()
            avail_var.set(mech.profile.available)
            tv.delete(*tv.get_children())
            for j in mech.my_assignments():
                tv.insert("", "end",
                    values=(j["id"], j["username"],
                            j["issue_type"], j["status"]))

        _refresh()

        def _sel_id():
            s = tv.selection()
            if not s:
                messagebox.showwarning("Select", "Select a request first.")
                return None
            return int(tv.item(s[0], "values")[0])

        def _accept():
            rid = _sel_id()
            if rid is None: return
            try:
                mech.accept_request(rid); _refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        def _reject():
            rid = _sel_id()
            if rid is None: return
            try:
                mech.reject_request(rid); _refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        def _complete():
            rid = _sel_id()
            if rid is None: return
            try:
                mech.complete_request(rid); _refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ab = ttk.Frame(self._body)
        ab.pack(anchor="w")
        ttk.Button(ab, text="Refresh",       command=_refresh          ).pack(side="left", padx=(0, 8))
        ttk.Button(ab, text="✓ Accept",      style="Grn.TButton", command=_accept  ).pack(side="left", padx=(0, 8))
        ttk.Button(ab, text="✕ Reject",      style="Dng.TButton", command=_reject  ).pack(side="left", padx=(0, 8))
        ttk.Button(ab, text="✔ Complete",    style="Vio.TButton", command=_complete).pack(side="left")

    # ══════════════════════════════════════════════════════════════
    #  USER PORTAL
    # ══════════════════════════════════════════════════════════════
    def _show_user_portal(self):
        self._clear()
        self._strip.configure(bg=GREEN)
        self._header("User Portal", "Register a new account or sign in",
                     back_cmd=self._show_home)

        row = ttk.Frame(self._body)
        row.pack(anchor="w", pady=(10, 0))
        ttk.Button(row, text="Register  →",
                   style="Grn.TButton",
                   command=lambda: self._user_auth("register")
                   ).pack(side="left", padx=(0, 12))
        ttk.Button(row, text="Login",
                   command=lambda: self._user_auth("login")
                   ).pack(side="left")

    def _user_auth(self, kind: str):
        self._clear()
        self._strip.configure(bg=GREEN)
        title = "Create Account" if kind == "register" else "Sign In"
        sub   = "Join to request roadside assistance" if kind == "register" \
                else "Welcome back"
        self._header(title, sub, back_cmd=self._show_user_portal)

        inner, outer = _card(self._body)
        outer.pack(anchor="w")
        inner.columnconfigure(1, weight=1)

        un = tk.StringVar(); pw = tk.StringVar(); ph = tk.StringVar()
        _form_entry(inner, "Username", un, 0)
        _form_entry(inner, "Password", pw, 1, show="*")
        next_row = 2
        if kind == "register":
            _form_entry(inner, "Phone", ph, 2)
            next_row = 3

        def _submit():
            try:
                if kind == "register":
                    user = User.register(un.get(), pw.get(), ph.get())
                else:
                    user = User.login(un.get(), pw.get())
                self._current_user = user
                self._show_user_dashboard(user)
            except ValidationError as e:
                messagebox.showerror("Error", str(e))

        btn_row = tk.Frame(inner, bg=SURFACE)
        btn_row.grid(row=next_row, column=0, columnspan=2,
                     sticky="e", pady=(16, 0))
        lbl = "Register →" if kind == "register" else "Login →"
        ttk.Button(btn_row, text=lbl,
                   style="Grn.TButton", command=_submit).pack(side="right")

    def _show_user_dashboard(self, user: User):
        self._clear()
        self._strip.configure(bg=GREEN)
        self._header(f"User  ·  {user.account.username}",
                     "Raise a request or track existing ones",
                     back_cmd=self._show_home)

        # ── Request form ──────────────────────────────────────────
        form = ttk.LabelFrame(self._body,
                              text="  Raise Breakdown Request  ",
                              padding=14)
        form.pack(fill="x", pady=(0, 16))
        form.columnconfigure(1, weight=1)
        form.columnconfigure(3, weight=1)

        issue_v = tk.StringVar(value=ISSUE_TYPES[0])
        lat_v   = tk.StringVar()
        lon_v   = tk.StringVar()
        desc_v  = tk.StringVar()

        # Row 0 – Issue type
        tk.Label(form, text="Issue Type", bg=SURFACE, fg=MUTED,
                 font=(MONO, 9)).grid(row=0, column=0, sticky="w",
                                      padx=(0, 8), pady=4)
        ttk.Combobox(form, textvariable=issue_v, values=ISSUE_TYPES,
                     state="readonly", width=24
                     ).grid(row=0, column=1, columnspan=2, sticky="ew",
                            pady=4, padx=(0, 0))

        # Row 1 – City picker (auto-fills lat/lon)
        _city_picker(form, "Your Location", 1, lat_v, lon_v,
                     bg=SURFACE, col_offset=0)
        form.columnconfigure(2, weight=1)

        # Row 2 – Description
        tk.Label(form, text="Description", bg=SURFACE, fg=MUTED,
                 font=(MONO, 9)).grid(row=2, column=0, sticky="w", pady=4)
        ttk.Entry(form, textvariable=desc_v, width=52
                  ).grid(row=2, column=1, columnspan=2, sticky="ew", pady=4)

        def _raise():
            try:
                if not lat_v.get() or not lon_v.get():
                    messagebox.showwarning("Location",
                        "Please select your city from the dropdown.")
                    return
                req = user.raise_request(
                    issue_v.get(),
                    float(lat_v.get()), float(lon_v.get()),
                    desc_v.get() or None)
                messagebox.showinfo("Created",
                    f"Request #{req.id} raised!\n"
                    "An admin will assign a mechanic shortly.")
                lat_v.set(""); lon_v.set(""); desc_v.set("")
                _refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(form, text="+ Create Request",
                   style="Grn.TButton", command=_raise
                   ).grid(row=3, column=2, sticky="e", pady=(8, 0))

        # ── My requests ───────────────────────────────────────────
        tk.Label(self._body, text="MY REQUESTS",
                 bg=BG, fg=GREEN, font=(MONO, 8, "bold")).pack(
            anchor="w", pady=(0, 6))

        tv, wrap = _tree(self._body,
            [("id",50),("issue",150),("status",110),
             ("mechanic",160),("phone",120)], height=9)
        wrap.pack(fill="both", expand=True, pady=(0, 8))

        def _refresh():
            tv.delete(*tv.get_children())
            for r in user.my_requests():
                tv.insert("", "end",
                    values=(r["id"], r["issue_type"], r["status"],
                            r["mechanic_name"] or "—",
                            r["mechanic_phone"] or "—"))

        _refresh()

        def _feedback():
            sel = tv.selection()
            if not sel:
                messagebox.showwarning("Select", "Select a request first.")
                return
            rid = int(tv.item(sel[0], "values")[0])
            FeedbackDialog(self, user, rid, on_done=_refresh)

        def _cancel():
            sel = tv.selection()
            if not sel:
                messagebox.showwarning("Select", "Select a request first.")
                return
            rid = int(tv.item(sel[0], "values")[0])
            try:
                user.cancel_request(rid); _refresh()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ub = ttk.Frame(self._body)
        ub.pack(anchor="w")
        ttk.Button(ub, text="Refresh",         command=_refresh ).pack(side="left", padx=(0, 8))
        ttk.Button(ub, text="★ Leave Feedback", style="Amb.TButton", command=_feedback).pack(side="left", padx=(0, 8))
        ttk.Button(ub, text="✕ Cancel Request", style="Dng.TButton", command=_cancel  ).pack(side="left")

    # ══════════════════════════════════════════════════════════════
    #  REPORTS
    # ══════════════════════════════════════════════════════════════
    def _show_reports(self):
        self._clear()
        self._strip.configure(bg=AMBER)
        self._header("Reports & Analytics",
                     "Assistance summary, bar chart and flowchart",
                     back_cmd=self._show_home)

        # Text report
        wrap = tk.Frame(self._body, bg=SURFACE,
                        highlightbackground=BORDER, highlightthickness=1)
        wrap.pack(fill="both", expand=True, pady=(0, 12))

        txt = tk.Text(wrap, bg=SURFACE, fg=TEXT, font=(MONO, 9),
                      wrap="none", relief="flat", padx=14, pady=10,
                      insertbackground=ACCENT,
                      selectbackground=ACCENT, selectforeground="#fff")
        vsb = ttk.Scrollbar(wrap, orient="vertical",   command=txt.yview)
        hsb = ttk.Scrollbar(wrap, orient="horizontal", command=txt.xview)
        txt.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        vsb.pack(side="right",  fill="y")
        hsb.pack(side="bottom", fill="x")
        txt.pack(fill="both", expand=True)
        txt.insert("1.0", assistance_report_table())
        txt.configure(state="disabled")

        # Action buttons
        ab = ttk.Frame(self._body)
        ab.pack(anchor="w")

        def _bar():
            try:
                p = requests_per_mechanic_chart()
                messagebox.showinfo("Saved", f"Bar chart saved:\n{p}")
            except Exception as e:
                messagebox.showerror("Error", str(e))

        def _flow():
            try:
                p = system_flowchart()
                messagebox.showinfo("Saved", f"Flowchart saved:\n{p}")
            except Exception as e:
                messagebox.showerror("Error", str(e))

        ttk.Button(ab, text="📊 Save Bar Chart",
                   style="Amb.TButton", command=_bar).pack(side="left", padx=(0, 10))
        ttk.Button(ab, text="🗺  Save Flowchart",
                   command=_flow).pack(side="left")


# ─────────────────────────────────────────────────────────────────
#  Feedback Dialog
# ─────────────────────────────────────────────────────────────────
class FeedbackDialog(tk.Toplevel):
    def __init__(self, parent, user: User, request_id: int, on_done=None):
        super().__init__(parent)
        self.title("Leave Feedback")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()                     # modal

        _accent_strip(self, AMBER)

        body = tk.Frame(self, bg=BG, padx=24, pady=20)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Leave Feedback",
                 bg=BG, fg=TEXT, font=(MONO, 14, "bold")).pack(anchor="w")
        tk.Label(body, text=f"Request #{request_id}",
                 bg=BG, fg=MUTED, font=(MONO, 9)).pack(anchor="w", pady=(2, 14))
        _sep(body).pack(fill="x", pady=(0, 14))

        rating_row = tk.Frame(body, bg=BG)
        rating_row.pack(fill="x", pady=(0, 10))
        tk.Label(rating_row, text="Rating (1–5)",
                 bg=BG, fg=TEXT, font=(MONO, 10)).pack(side="left", padx=(0, 12))
        rating = tk.IntVar(value=5)
        ttk.Spinbox(rating_row, from_=1, to=5,
                    textvariable=rating, width=5).pack(side="left")

        comment_row = tk.Frame(body, bg=BG)
        comment_row.pack(fill="x", pady=(0, 20))
        tk.Label(comment_row, text="Comment",
                 bg=BG, fg=TEXT, font=(MONO, 10)).pack(side="left", padx=(0, 12))
        comment = tk.StringVar()
        ttk.Entry(comment_row, textvariable=comment, width=34
                  ).pack(side="left", fill="x", expand=True)

        def _save():
            try:
                user.leave_feedback(request_id, int(rating.get()),
                                    comment.get() or None)
                messagebox.showinfo("Saved", "Feedback submitted. Thank you!")
                if on_done:
                    on_done()
                self.destroy()
            except Exception as e:
                messagebox.showerror("Error", str(e))

        btn_row = tk.Frame(body, bg=BG)
        btn_row.pack(anchor="e")
        ttk.Button(btn_row, text="Cancel",
                   style="Ghost.TButton",
                   command=self.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(btn_row, text="Submit →",
                   style="Amb.TButton", command=_save).pack(side="left")


# ─────────────────────────────────────────────────────────────────
#  Entry point
# ─────────────────────────────────────────────────────────────────
def run():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    run()