"""
main.py
=======
Entry point for Vehicle Break-Down Assistance (VBA).

Run:
    python main.py          → interactive menu
    python main.py --demo   → automated sample run (no user input required)
"""

from __future__ import annotations
import sys
import os

# Add parent directory so "vba" package can be imported when running directly
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from vba.database import init_db
from vba.utils    import banner, section, ok, err, info, THICK, DIVIDER
from vba.admin    import Admin, admin_menu
from vba.mechanic import Mechanic, mechanic_menu
from vba.user     import User, user_menu
from vba.reports  import (
    requests_per_mechanic_chart,
    system_flowchart,
    assistance_report_table,
)


# ══════════════════════════════════════════════════════════════════════════════
#  Interactive main menu
# ══════════════════════════════════════════════════════════════════════════════
def main_menu() -> None:
    init_db()
    while True:
        banner("Vehicle Break-Down Assistance  v1.0")
        print("""
    [1] Admin module
    [2] Mechanic module
    [3] User module
    [4] Generate bar chart (requests per mechanic)
    [5] Generate system flowchart
    [6] View full assistance report
    [0] Exit
""")
        choice = input("  Choose a module: ").strip()

        if choice == "1":
            admin_menu()
        elif choice == "2":
            mechanic_menu()
        elif choice == "3":
            user_menu()
        elif choice == "4":
            try:
                path = requests_per_mechanic_chart()
                ok(f"Bar chart saved → {path}")
            except Exception as e:
                err(str(e))
        elif choice == "5":
            try:
                path = system_flowchart()
                ok(f"Flowchart saved → {path}")
            except Exception as e:
                err(str(e))
        elif choice == "6":
            section("Full Assistance Report")
            print(assistance_report_table())
        elif choice == "0":
            ok("Goodbye!")
            break
        else:
            info("Invalid choice.")


# ══════════════════════════════════════════════════════════════════════════════
#  Automated demo run  (python main.py --demo)
# ══════════════════════════════════════════════════════════════════════════════
def run_demo() -> None:
    """
    Seed the database and demonstrate every major feature without any
    user interaction.  Shows sample output for each module.
    """
    init_db()

    banner("DEMO – Vehicle Break-Down Assistance System")
    print("  This demo seeds the database and walks through every workflow.\n")

    # ── 1. Admin: add mechanics ───────────────────────────────────────────────
    section("1 · Admin  –  Adding Mechanics")
    admin = Admin.login("admin", "admin123")
    ok(f"Admin '{admin.username}' logged in.")

    mechanics_data = [
        ("Ramesh Kumar",  "+919811001100", "pass111", 28.6139,  77.2090),
        ("Sunil Sharma",  "+919822002200", "pass222", 28.7041,  77.1025),
        ("Priya Nair",    "+919833003300", "pass333", 28.5355,  77.3910),
        ("Arjun Singh",   "+919844004400", "pass444", 28.4595,  77.0266),
    ]

    mech_ids = []
    for name, phone, pwd, lat, lon in mechanics_data:
        try:
            mid = admin.add_mechanic(name, phone, pwd, lat, lon)
            ok(f"Added mechanic: {name}  (id={mid})")
            mech_ids.append(mid)
        except Exception as e:
            info(f"(skip – already exists): {e}")

    # ── 2. Show mechanics table ───────────────────────────────────────────────
    section("2 · Admin  –  Mechanic List")
    from tabulate import tabulate
    mechs = admin.list_mechanics()
    print(tabulate(
        [[m["id"], m["name"], m["phone"],
          m["latitude"], m["longitude"],
          "✓" if m["available"] else "✗"] for m in mechs],
        headers=["ID", "Name", "Phone", "Lat", "Lon", "Avail"],
        tablefmt="rounded_outline",
    ))

    # ── 3. Users register & raise requests ───────────────────────────────────
    section("3 · Users  –  Register & Raise Requests")
    users_data = [
        ("alice",   "alicepwd",   "+919900000001", "Petrol Shortage",  28.6500, 77.2300, "Car ran out of petrol on highway"),
        ("bob",     "bobpwd",     "+919900000002", "Tyre Puncture",    28.7100, 77.1200, "Front tyre burst"),
        ("charlie", "charliepwd", "+919900000003", "Battery Dead",     28.5100, 77.4000, "Car won't start – dead battery"),
        ("diana",   "dianapwd",   "+919900000004", "Engine Failure",   28.4800, 77.0500, "Engine stalled on road"),
    ]

    request_ids = []
    for uname, pwd, phone, issue, lat, lon, desc in users_data:
        try:
            u = User.register(uname, pwd, phone)
            ok(f"Registered user: {uname}")
        except Exception:
            u = User.login(uname, pwd)
            ok(f"User logged in:  {uname}")
        try:
            req = u.raise_request(issue, lat, lon, desc)
            ok(f"  → Request #{req.id}: [{issue}] at ({lat}, {lon})")
            request_ids.append(req.id)
        except Exception as e:
            info(f"  (skipping request – {e})")

    # ── 4. Admin assigns mechanics ────────────────────────────────────────────
    section("4 · Admin  –  Assigning Nearest Mechanics")
    for rid in request_ids:
        try:
            assigned = admin.assign_nearest(rid)
            ok(
                f"Request #{rid}  →  {assigned.name} "
                f"({assigned.phone})  [{assigned.distance_km:.2f} km away]"
            )
        except Exception as e:
            info(f"  Request #{rid}: {e}")

    # ── 5. Mechanics accept and complete ──────────────────────────────────────
    section("5 · Mechanics  –  Accept & Complete Requests")
    mech_logins = [
        ("+919811001100", "pass111"),
        ("+919822002200", "pass222"),
        ("+919833003300", "pass333"),
        ("+919844004400", "pass444"),
    ]
    for phone, pwd in mech_logins:
        try:
            mech = Mechanic.login(phone, pwd)
            jobs = mech.my_assignments()
            for job in jobs:
                if job["status"] == "assigned":
                    mech.accept_request(job["id"])
                    ok(f"  {mech.profile.name} accepted request #{job['id']}")
                    mech.complete_request(job["id"])
                    ok(f"  {mech.profile.name} completed request #{job['id']}")
        except Exception as e:
            info(f"  ({phone}): {e}")

    # ── 6. Users leave feedback ───────────────────────────────────────────────
    section("6 · Users  –  Leaving Feedback")
    feedbacks = [
        ("alice",   "alicepwd",   5, "Excellent service, very prompt!"),
        ("bob",     "bobpwd",     4, "Fixed quickly but took a bit long."),
        ("charlie", "charliepwd", 5, "Great, got me going in 20 minutes."),
        ("diana",   "dianapwd",   3, "Service was okay, mechanic was a bit rude."),
    ]
    for uname, pwd, rating, comment in feedbacks:
        try:
            u    = User.login(uname, pwd)
            reqs = u.my_requests()
            done = [r for r in reqs if r["status"] == "completed"]
            if done:
                u.leave_feedback(done[0]["id"], rating, comment)
                rid_ = done[0]["id"]
                ok(f'  {uname} rated request #{rid_}: {rating}\u2605 \u2013 "{comment}"')
        except Exception as e:
            info(f"  ({uname}): {e}")

    # ── 7. Admin report table ─────────────────────────────────────────────────
    section("7 · Admin  –  Full Assistance Report (table)")
    print(assistance_report_table())

    # ── 8. Per-mechanic stats ─────────────────────────────────────────────────
    section("8 · Admin  –  Per-Mechanic Statistics")
    stats = admin.report_per_mechanic()
    print(tabulate(
        [[s["name"], s["total"], s["completed"],
          s["avg_rating"] or "—"] for s in stats],
        headers=["Mechanic", "Assigned", "Completed", "Avg Rating"],
        tablefmt="rounded_outline",
    ))

    # ── 9. Bar chart ──────────────────────────────────────────────────────────
    section("9 · Generating Bar Chart")
    try:
        chart_path = requests_per_mechanic_chart()
        ok(f"Bar chart saved → {chart_path}")
    except Exception as e:
        err(str(e))

    # ── 10. Flowchart ─────────────────────────────────────────────────────────
    section("10 · Generating System Flowchart")
    try:
        flow_path = system_flowchart()
        ok(f"Flowchart saved → {flow_path}")
    except Exception as e:
        err(str(e))

    # ── README ────────────────────────────────────────────────────────────────
    print(f"\n{THICK}")
    print(README)
    print(THICK)

    ok("Demo complete.  Check the vba/reports/ directory for PNG files.")


# ══════════════════════════════════════════════════════════════════════════════
#  README embedded in code
# ══════════════════════════════════════════════════════════════════════════════
README = """
╔══════════════════════════════════════════════════════════════════════════════╗
║          VEHICLE BREAK-DOWN ASSISTANCE SYSTEM  –  README                   ║
╚══════════════════════════════════════════════════════════════════════════════╝

PURPOSE
───────
Connects vehicle owners who have broken down (petrol shortage, tyre puncture,
engine failure, etc.) with nearby certified mechanics, co-ordinated by an admin.

PROJECT STRUCTURE
─────────────────
  vba/
    __init__.py     – package marker
    database.py     – SQLite schema + connection helper
    utils.py        – shared constants, validators, haversine distance
    admin.py        – Admin class + text UI (add/update/delete mechanics,
                      assign nearest mechanic, reports)
    mechanic.py     – Mechanic class + text UI (login, availability,
                      accept/reject/complete requests)
    user.py         – User class + text UI (register, login, raise request,
                      view status, feedback)
    reports.py      – matplotlib bar chart + flowchart + tabulate report
    data/
      vba.db        – SQLite database (auto-created)
    reports/
      requests_per_mechanic.png
      system_flowchart.png
  main.py           – entry point (interactive menu or --demo)

HOW TO RUN
──────────
  # Interactive mode
  python main.py

  # Automated demo (no input required)
  python main.py --demo

DEPENDENCIES
────────────
  pip install tabulate matplotlib

DATABASE SCHEMA
───────────────
  admins     – id, username, password
  mechanics  – id, name, phone, password, latitude, longitude, available
  users      – id, username, password, phone
  requests   – id, user_id, issue_type, description, latitude, longitude,
               status, mechanic_id, created_at, completed_at
  feedback   – id, request_id, rating, comment, created_at

REQUEST LIFECYCLE
─────────────────
  pending → (admin assigns) → assigned → (mechanic accepts) → in_progress
         → (mechanic completes) → completed

MECHANIC ASSIGNMENT ALGORITHM
──────────────────────────────
  The admin triggers assignment.  The system fetches all mechanics where
  available=1, computes the Haversine great-circle distance from the
  request's GPS co-ordinates to each mechanic's location, and picks the
  nearest one.  That mechanic is marked unavailable until they complete
  or reject the job.

DEFAULT ADMIN CREDENTIALS
──────────────────────────
  username: admin    password: admin123
  (Change in production by updating the admins table.)

ISSUE TYPES SUPPORTED
──────────────────────
  Petrol Shortage · Engine Failure · Tyre Puncture · Battery Dead
  Brake Failure · Overheating · Electrical Fault · Other
"""


# ══════════════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    if "--demo" in sys.argv:
        run_demo()
    else:
        main_menu()