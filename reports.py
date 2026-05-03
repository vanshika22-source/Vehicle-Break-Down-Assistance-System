"""
reports.py
==========
Visualisation layer for Vehicle Break-Down Assistance.

Provides:
  * requests_per_mechanic_chart() – horizontal bar chart (PNG)
  * system_flowchart()            – workflow flowchart (PNG)
  * assistance_report_table()     – formatted text table (str)
"""

from __future__ import annotations
import os
import textwrap

import matplotlib
matplotlib.use("Agg")                           # headless backend
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

from tabulate import tabulate

from .database import get_conn

REPORTS_DIR = os.path.join(os.path.dirname(__file__), "reports")


def _ensure_dir() -> str:
    os.makedirs(REPORTS_DIR, exist_ok=True)
    return REPORTS_DIR


# ──────────────────────────────────────────────────────────────────────────────
# 1.  Bar chart – requests per mechanic
# ──────────────────────────────────────────────────────────────────────────────
def requests_per_mechanic_chart(output_path: str | None = None) -> str:
    """
    Generate a horizontal bar chart showing how many requests each mechanic
    has handled (total assigned vs completed).

    Parameters
    ----------
    output_path : str, optional
        Where to save the PNG. Defaults to reports/requests_per_mechanic.png.

    Returns
    -------
    str  – absolute path to the saved PNG.
    """
    sql = """
        SELECT m.name,
               COUNT(r.id)                                             AS total,
               SUM(CASE WHEN r.status = 'completed' THEN 1 ELSE 0 END) AS completed
        FROM mechanics m
        LEFT JOIN requests r ON r.mechanic_id = m.id
        GROUP BY m.id
        ORDER BY total DESC
    """
    with get_conn() as conn:
        rows = conn.execute(sql).fetchall()

    if not rows:
        # Return a placeholder chart when there's no data yet
        rows = []  # handled below

    names     = [r["name"]      for r in rows] if rows else ["No data"]
    totals    = [r["total"]     for r in rows] if rows else [0]
    completed = [r["completed"] for r in rows] if rows else [0]
    pending   = [t - c for t, c in zip(totals, completed)]

    y = range(len(names))

    # ── Styling ───────────────────────────────────────────────────────────────
    BG    = "#0F1117"
    SURF  = "#1A1D27"
    BLUE  = "#4F7CFF"
    GREEN = "#34D399"
    MUTED = "#6B7280"
    TEXT  = "#E8EAF6"

    fig, ax = plt.subplots(figsize=(10, max(4, len(names) * 0.9 + 2)))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(SURF)

    bar_h = 0.35
    bars_total    = ax.barh([i + bar_h/2 for i in y], totals,    height=bar_h,
                            color=BLUE,  label="Total Assigned",  zorder=3)
    bars_complete = ax.barh([i - bar_h/2 for i in y], completed, height=bar_h,
                            color=GREEN, label="Completed",        zorder=3)

    # Value labels on bars
    for bar in bars_total:
        w = bar.get_width()
        if w:
            ax.text(w + 0.05, bar.get_y() + bar.get_height() / 2,
                    str(int(w)), va="center", ha="left", color=TEXT, fontsize=9)
    for bar in bars_complete:
        w = bar.get_width()
        if w:
            ax.text(w + 0.05, bar.get_y() + bar.get_height() / 2,
                    str(int(w)), va="center", ha="left", color=TEXT, fontsize=9)

    ax.set_yticks(list(y))
    ax.set_yticklabels(names, color=TEXT, fontsize=10)
    ax.set_xlabel("Number of Requests", color=MUTED, fontsize=10)
    ax.set_title("Requests Handled per Mechanic",
                 color=TEXT, fontsize=14, fontweight="bold", pad=16)

    ax.tick_params(colors=MUTED, which="both")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    for spine in ("left", "bottom"):
        ax.spines[spine].set_color(MUTED)

    ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    ax.grid(axis="x", color=MUTED, alpha=0.2, linestyle="--", zorder=0)

    legend = ax.legend(facecolor=SURF, edgecolor=MUTED, labelcolor=TEXT,
                       fontsize=9, loc="lower right")

    # Footnote
    fig.text(0.01, 0.01,
             "Vehicle Break-Down Assistance System",
             color=MUTED, fontsize=7, ha="left")

    plt.tight_layout()

    out = output_path or os.path.join(_ensure_dir(), "requests_per_mechanic.png")
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return os.path.abspath(out)


# ──────────────────────────────────────────────────────────────────────────────
# 2.  System flowchart
# ──────────────────────────────────────────────────────────────────────────────
def system_flowchart(output_path: str | None = None) -> str:
    """
    Render a flowchart of the system workflow and save it as a PNG.

    Returns
    -------
    str  – absolute path to the saved PNG.
    """
    BG    = "#0F1117"
    SURF  = "#1A1D27"
    BLUE  = "#4F7CFF"
    VIOLET= "#7B5CFA"
    GREEN = "#34D399"
    RED   = "#F87171"
    AMBER = "#FBBF24"
    TEXT  = "#E8EAF6"
    MUTED = "#6B7280"

    fig, ax = plt.subplots(figsize=(13, 18))
    fig.patch.set_facecolor(BG)
    ax.set_facecolor(BG)
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 18)
    ax.axis("off")

    def box(cx, cy, w, h, label, color, text_color=TEXT, fontsize=9, style="round,pad=0.1"):
        fancy = FancyBboxPatch((cx - w/2, cy - h/2), w, h,
                               boxstyle=style,
                               facecolor=color, edgecolor=MUTED,
                               linewidth=0.8, zorder=3)
        ax.add_patch(fancy)
        wrapped = textwrap.fill(label, width=22)
        ax.text(cx, cy, wrapped, ha="center", va="center",
                color=text_color, fontsize=fontsize,
                fontweight="bold", zorder=4, linespacing=1.3)

    def diamond(cx, cy, w, h, label, color=AMBER):
        xs = [cx,      cx+w/2, cx,      cx-w/2, cx]
        ys = [cy+h/2,  cy,     cy-h/2,  cy,     cy+h/2]
        ax.fill(xs, ys, color=color, zorder=3)
        ax.plot(xs, ys, color=MUTED, linewidth=0.8, zorder=4)
        ax.text(cx, cy, label, ha="center", va="center",
                color="#0F1117", fontsize=8, fontweight="bold", zorder=5)

    def arrow(x1, y1, x2, y2, label="", color=MUTED):
        ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                    arrowprops=dict(arrowstyle="-|>", color=color,
                                   lw=1.2, mutation_scale=14), zorder=2)
        if label:
            mx, my = (x1+x2)/2, (y1+y2)/2
            ax.text(mx+0.1, my, label, color=MUTED, fontsize=7.5, va="center")

    # ── Column centres ────────────────────────────────────────────────────────
    CX_U = 2.5    # User
    CX_A = 6.5    # Admin
    CX_M = 10.5   # Mechanic

    # Column headers
    for cx, lbl, col in [(CX_U, "USER", GREEN), (CX_A, "ADMIN", BLUE), (CX_M, "MECHANIC", VIOLET)]:
        ax.text(cx, 17.4, lbl, ha="center", va="center",
                color=col, fontsize=12, fontweight="bold")
        ax.axvline(cx, ymin=0.01, ymax=0.96, color=col, alpha=0.08, linewidth=40, zorder=0)

    ax.set_title("Vehicle Break-Down Assistance – System Flowchart",
                 color=TEXT, fontsize=13, fontweight="bold", pad=14)

    # ── Nodes (cx, cy, w, h, label, color) ───────────────────────────────────
    box(CX_U,  16.5, 2.6, 0.55, "User registers / logs in", GREEN)
    box(CX_U,  15.5, 2.6, 0.55, "Raises breakdown request\n(issue + GPS location)", GREEN)
    box(CX_A,  14.5, 2.6, 0.55, "Admin views\npending requests", BLUE)
    box(CX_A,  13.5, 2.6, 0.55, "Assigns nearest\navailable mechanic", BLUE)

    diamond(CX_A, 12.3, 2.8, 0.8, "Mechanic\nAvailable?")

    box(CX_M,  11.4, 2.6, 0.55, "Mechanic receives\nassignment", VIOLET)
    box(CX_M,  10.4, 2.6, 0.55, "Accepts or\nRejects request", VIOLET)

    diamond(CX_M, 9.2, 2.8, 0.8, "Accepted?")

    box(CX_M,  8.1, 2.6, 0.55, "Travels to user\n& provides service", VIOLET)
    box(CX_M,  7.1, 2.6, 0.55, "Marks request\ncompleted", GREEN)
    box(CX_U,  6.1, 2.6, 0.55, "User views\nupdated status", GREEN)
    box(CX_U,  5.1, 2.6, 0.55, "User leaves\nfeedback (rating)", GREEN)
    box(CX_A,  4.1, 2.6, 0.55, "Admin generates\nreports & charts", BLUE)
    box(6.5,   2.9, 3.2, 0.55, "END", RED, fontsize=10)

    # ── Arrows ────────────────────────────────────────────────────────────────
    arrow(CX_U,  16.22, CX_U,  15.77)
    arrow(CX_U,  15.22, CX_A,  14.77)
    arrow(CX_A,  14.22, CX_A,  13.77)
    arrow(CX_A,  13.22, CX_A,  12.70)

    # No available → loop back
    ax.annotate("", xy=(CX_A, 13.22), xytext=(CX_A - 1.6, 12.30),
                arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.1,
                                connectionstyle="arc3,rad=0.0",
                                mutation_scale=12), zorder=2)
    ax.text(CX_A - 2.15, 12.85, "No – retry", color=RED, fontsize=7.5)

    # Available yes → mechanic
    arrow(CX_A + 1.4, 12.30, CX_M,  11.67, "Yes")
    arrow(CX_M,       11.12, CX_M,  10.67)
    arrow(CX_M,       10.12, CX_M,   9.60)

    # Rejected → back to pending
    ax.annotate("", xy=(CX_A, 13.22), xytext=(CX_M + 1.5, 9.20),
                arrowprops=dict(arrowstyle="-|>", color=RED, lw=1.1,
                                connectionstyle="arc3,rad=-0.35",
                                mutation_scale=12), zorder=2)
    ax.text(CX_M + 1.6, 11.5, "Rejected\n(reassign)", color=RED, fontsize=7.5)

    # Accepted yes
    arrow(CX_M,   8.80, CX_M,  8.37)
    arrow(CX_M,   7.82, CX_M,  7.37)
    arrow(CX_M,   6.82, CX_U,  6.37)
    arrow(CX_U,   5.82, CX_U,  5.37)
    arrow(CX_U,   4.82, CX_A,  4.37)
    arrow(CX_A,   3.82, 6.5,   3.17)

    plt.tight_layout()
    out = output_path or os.path.join(_ensure_dir(), "system_flowchart.png")
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=BG)
    plt.close(fig)
    return os.path.abspath(out)


# ──────────────────────────────────────────────────────────────────────────────
# 3.  Text report
# ──────────────────────────────────────────────────────────────────────────────
def assistance_report_table() -> str:
    """
    Return a formatted text table of all requests for display in the terminal
    or the GUI text widget.
    """
    sql = """
        SELECT r.id,
               u.username,
               r.issue_type,
               r.status,
               m.name        AS mechanic,
               m.phone       AS mech_phone,
               ROUND(AVG(f.rating), 1) AS avg_rating,
               r.created_at,
               r.completed_at
        FROM requests r
        JOIN users u ON u.id = r.user_id
        LEFT JOIN mechanics  m ON m.id  = r.mechanic_id
        LEFT JOIN feedback   f ON f.request_id = r.id
        GROUP BY r.id
        ORDER BY r.id DESC
    """
    with get_conn() as conn:
        rows = conn.execute(sql).fetchall()

    if not rows:
        return "  No requests recorded yet.\n"

    data = [
        [
            r["id"],
            r["username"],
            r["issue_type"],
            r["status"],
            r["mechanic"] or "—",
            r["avg_rating"] or "—",
            (r["created_at"]   or "")[:16],
            (r["completed_at"] or "")[:16] or "—",
        ]
        for r in rows
    ]
    return tabulate(
        data,
        headers=["ID", "User", "Issue", "Status",
                 "Mechanic", "Rating", "Created", "Completed"],
        tablefmt="rounded_outline",
    )