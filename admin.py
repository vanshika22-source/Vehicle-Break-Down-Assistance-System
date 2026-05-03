"""
admin.py
========
Admin module – manages mechanics, views requests, assigns help,
and generates tabular reports.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from tabulate import tabulate

from .database import get_conn
from .utils import (
    DIVIDER, ValidationError,
    banner, section, ok, err, info,
    prompt, choose, require, validate_phone,
    validate_coords, haversine_km,
)


# ── Data class returned by assign_nearest ──────────────────────────────────
@dataclass
class AssignedMechanic:
    mechanic_id: int
    name: str
    phone: str
    distance_km: float


# ══════════════════════════════════════════════════════════════════════════════
class Admin:
    """
    Represents an authenticated administrator.

    Responsibilities
    ----------------
    * CRUD operations on mechanic profiles
    * Viewing and assigning breakdown requests
    * Generating assistance reports
    """

    def __init__(self, admin_id: int, username: str) -> None:
        self.admin_id = admin_id
        self.username = username

    # ── Authentication ──────────────────────────────────────────────────────
    @classmethod
    def login(cls, username: str, password: str) -> "Admin":
        """
        Authenticate an admin by username + password.

        Raises
        ------
        ValidationError
            If credentials are invalid.
        """
        require(username, "Username")
        require(password, "Password")
        with get_conn() as conn:
            row = conn.execute(
                "SELECT id, username FROM admins WHERE username=? AND password=?",
                (username, password),
            ).fetchone()
        if not row:
            raise ValidationError("Invalid admin username or password.")
        return cls(admin_id=row["id"], username=row["username"])

    # ── Mechanic management ─────────────────────────────────────────────────
    def add_mechanic(
        self,
        name: str,
        phone: str,
        password: str,
        latitude: float = 0.0,
        longitude: float = 0.0,
    ) -> int:
        """
        Add a new mechanic profile.

        Returns
        -------
        int
            The newly created mechanic's database ID.
        """
        name = require(name, "Name")
        phone = validate_phone(phone)
        password = require(password, "Password")
        lat, lon = validate_coords(latitude, longitude)

        with get_conn() as conn:
            # Check uniqueness of phone
            exists = conn.execute(
                "SELECT 1 FROM mechanics WHERE phone=?", (phone,)
            ).fetchone()
            if exists:
                raise ValidationError(f"A mechanic with phone '{phone}' already exists.")
            cur = conn.execute(
                """INSERT INTO mechanics(name, phone, password, latitude, longitude, available)
                   VALUES (?, ?, ?, ?, ?, 1)""",
                (name, phone, password, lat, lon),
            )
            return cur.lastrowid

    def update_mechanic(
        self,
        mechanic_id: int,
        name: Optional[str] = None,
        phone: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        available: Optional[bool] = None,
    ) -> None:
        """Update one or more fields of a mechanic profile."""
        with get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM mechanics WHERE id=?", (mechanic_id,)
            ).fetchone()
            if not row:
                raise ValidationError(f"No mechanic with id={mechanic_id}.")

            new_name  = require(name, "Name") if name is not None else row["name"]
            new_phone = validate_phone(phone) if phone is not None else row["phone"]
            new_lat   = latitude  if latitude  is not None else row["latitude"]
            new_lon   = longitude if longitude is not None else row["longitude"]
            new_avail = (1 if available else 0) if available is not None else row["available"]

            validate_coords(new_lat, new_lon)

            conn.execute(
                """UPDATE mechanics
                   SET name=?, phone=?, latitude=?, longitude=?, available=?
                   WHERE id=?""",
                (new_name, new_phone, new_lat, new_lon, new_avail, mechanic_id),
            )

    def delete_mechanic(self, mechanic_id: int) -> None:
        """Remove a mechanic from the system (only if they have no active requests)."""
        with get_conn() as conn:
            active = conn.execute(
                "SELECT 1 FROM requests WHERE mechanic_id=? AND status NOT IN ('completed','cancelled')",
                (mechanic_id,),
            ).fetchone()
            if active:
                raise ValidationError(
                    "Cannot delete mechanic – they have active (non-completed) requests."
                )
            conn.execute("DELETE FROM mechanics WHERE id=?", (mechanic_id,))

    def list_mechanics(self) -> list[dict]:
        """Return all mechanics as a list of dicts."""
        with get_conn() as conn:
            rows = conn.execute("SELECT * FROM mechanics ORDER BY id").fetchall()
        return [dict(r) for r in rows]

    # ── Request management ──────────────────────────────────────────────────
    def view_requests(self, status_filter: Optional[str] = None) -> list[dict]:
        """
        Return all requests joined with user and mechanic names.

        Parameters
        ----------
        status_filter : str, optional
            If provided, only return requests with this status.
        """
        sql = """
            SELECT r.id, u.username, r.issue_type, r.description,
                   r.latitude, r.longitude, r.status,
                   m.name  AS mechanic_name,
                   m.phone AS mechanic_phone,
                   r.created_at, r.completed_at
            FROM requests r
            JOIN users u ON u.id = r.user_id
            LEFT JOIN mechanics m ON m.id = r.mechanic_id
        """
        params: tuple = ()
        if status_filter:
            sql += " WHERE r.status = ?"
            params = (status_filter,)
        sql += " ORDER BY r.id DESC"

        with get_conn() as conn:
            rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]

    def assign_nearest(self, request_id: int) -> AssignedMechanic:
        """
        Find the nearest available mechanic and assign them to *request_id*.

        Algorithm
        ---------
        Fetch all available mechanics, compute haversine distance from the
        request's GPS co-ordinates to each mechanic, pick the closest one,
        and update both the request status and mechanic availability.

        Raises
        ------
        ValidationError
            If the request is not in 'pending' state or no mechanics are free.
        """
        with get_conn() as conn:
            req = conn.execute(
                "SELECT * FROM requests WHERE id=?", (request_id,)
            ).fetchone()
            if not req:
                raise ValidationError(f"No request with id={request_id}.")
            if req["status"] != "pending":
                raise ValidationError(
                    f"Request {request_id} is already '{req['status']}' – cannot reassign."
                )

            mechanics = conn.execute(
                "SELECT * FROM mechanics WHERE available=1"
            ).fetchall()
            if not mechanics:
                raise ValidationError("No mechanics are currently available.")

            # Find closest by haversine distance
            best = min(
                mechanics,
                key=lambda m: haversine_km(
                    req["latitude"], req["longitude"],
                    m["latitude"], m["longitude"]
                ),
            )
            dist = haversine_km(
                req["latitude"], req["longitude"],
                best["latitude"], best["longitude"]
            )

            # Assign
            conn.execute(
                "UPDATE requests SET mechanic_id=?, status='assigned' WHERE id=?",
                (best["id"], request_id),
            )
            conn.execute(
                "UPDATE mechanics SET available=0 WHERE id=?", (best["id"],)
            )

        return AssignedMechanic(
            mechanic_id=best["id"],
            name=best["name"],
            phone=best["phone"],
            distance_km=dist,
        )

    # ── Reports ─────────────────────────────────────────────────────────────
    def report_summary(self) -> str:
        """Return a nicely formatted text table summarising all requests."""
        rows = self.view_requests()
        if not rows:
            return "  No requests in the system yet."

        table_data = [
            [
                r["id"],
                r["username"],
                r["issue_type"],
                r["status"],
                r["mechanic_name"] or "—",
                (r["created_at"] or "")[:16],
            ]
            for r in rows
        ]
        return tabulate(
            table_data,
            headers=["ID", "User", "Issue", "Status", "Mechanic", "Created"],
            tablefmt="rounded_outline",
        )

    def report_per_mechanic(self) -> list[dict]:
        """
        Return per-mechanic counts: total assigned, total completed, avg rating.
        Used by the bar-chart visualisation.
        """
        sql = """
            SELECT m.name,
                   COUNT(r.id)                                   AS total,
                   SUM(CASE WHEN r.status='completed' THEN 1 ELSE 0 END) AS completed,
                   ROUND(AVG(f.rating), 2)                       AS avg_rating
            FROM mechanics m
            LEFT JOIN requests r  ON r.mechanic_id = m.id
            LEFT JOIN feedback f  ON f.request_id  = r.id
            GROUP BY m.id
            ORDER BY total DESC
        """
        with get_conn() as conn:
            rows = conn.execute(sql).fetchall()
        return [dict(r) for r in rows]


# ══════════════════════════════════════════════════════════════════════════════
#  Text-menu UI
# ══════════════════════════════════════════════════════════════════════════════
def _admin_login_prompt() -> Admin:
    section("Admin Login")
    username = prompt("Username")
    password = prompt("Password", secret=True)
    return Admin.login(username, password)


def admin_menu() -> None:
    """Interactive text menu for the Admin module."""
    try:
        admin = _admin_login_prompt()
    except ValidationError as e:
        err(str(e))
        return

    ok(f"Welcome, {admin.username}!")

    while True:
        banner(f"Admin Dashboard  [{admin.username}]")
        print("""
    [1] Add mechanic
    [2] Update mechanic
    [3] Delete mechanic
    [4] List mechanics
    [5] View all requests
    [6] Assign nearest mechanic to a pending request
    [7] View assistance report (table)
    [8] View per-mechanic stats
    [0] Logout
""")
        choice = input("  Choice: ").strip()

        # ── [1] Add mechanic ──────────────────────────────────────────────
        if choice == "1":
            section("Add Mechanic")
            try:
                name  = prompt("Name")
                phone = prompt("Phone")
                pwd   = prompt("Password", secret=True)
                lat   = float(prompt("Latitude  (e.g. 28.6139)"))
                lon   = float(prompt("Longitude (e.g. 77.2090)"))
                mid   = admin.add_mechanic(name, phone, pwd, lat, lon)
                ok(f"Mechanic added with ID = {mid}.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [2] Update mechanic ───────────────────────────────────────────
        elif choice == "2":
            section("Update Mechanic")
            mechs = admin.list_mechanics()
            if not mechs:
                info("No mechanics in the system.")
                continue
            print(tabulate(
                [[m["id"], m["name"], m["phone"],
                  "yes" if m["available"] else "no"] for m in mechs],
                headers=["ID", "Name", "Phone", "Available"],
                tablefmt="simple"
            ))
            try:
                mid  = int(prompt("Mechanic ID to update"))
                name = prompt("New name   (blank = keep)")  or None
                ph   = prompt("New phone  (blank = keep)")  or None
                lat  = prompt("New lat    (blank = keep)")
                lon  = prompt("New lon    (blank = keep)")
                av   = prompt("Available? y/n (blank = keep)")
                admin.update_mechanic(
                    mid,
                    name=name,
                    phone=ph,
                    latitude=float(lat) if lat else None,
                    longitude=float(lon) if lon else None,
                    available=(av.lower() == "y") if av else None,
                )
                ok("Mechanic updated.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [3] Delete mechanic ───────────────────────────────────────────
        elif choice == "3":
            section("Delete Mechanic")
            try:
                mid = int(prompt("Mechanic ID to delete"))
                confirm = prompt(f"Type 'yes' to confirm deletion of mechanic {mid}")
                if confirm.lower() == "yes":
                    admin.delete_mechanic(mid)
                    ok("Mechanic deleted.")
                else:
                    info("Cancelled.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [4] List mechanics ────────────────────────────────────────────
        elif choice == "4":
            section("All Mechanics")
            mechs = admin.list_mechanics()
            if not mechs:
                info("No mechanics registered yet.")
            else:
                print(tabulate(
                    [[m["id"], m["name"], m["phone"],
                      m["latitude"], m["longitude"],
                      "✓" if m["available"] else "✗"] for m in mechs],
                    headers=["ID", "Name", "Phone", "Lat", "Lon", "Avail"],
                    tablefmt="rounded_outline",
                ))

        # ── [5] View requests ─────────────────────────────────────────────
        elif choice == "5":
            section("All Requests")
            print(admin.report_summary())

        # ── [6] Assign mechanic ───────────────────────────────────────────
        elif choice == "6":
            section("Assign Nearest Mechanic")
            pending = admin.view_requests(status_filter="pending")
            if not pending:
                info("No pending requests.")
                continue
            print(tabulate(
                [[r["id"], r["username"], r["issue_type"],
                  r["latitude"], r["longitude"]] for r in pending],
                headers=["ID", "User", "Issue", "Lat", "Lon"],
                tablefmt="simple",
            ))
            try:
                rid = int(prompt("Request ID to assign"))
                assigned = admin.assign_nearest(rid)
                ok(
                    f"Assigned → {assigned.name}  |  "
                    f"Phone: {assigned.phone}  |  "
                    f"Distance: {assigned.distance_km:.2f} km"
                )
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [7] Assistance report ─────────────────────────────────────────
        elif choice == "7":
            section("Assistance Report")
            print(admin.report_summary())

        # ── [8] Per-mechanic stats ────────────────────────────────────────
        elif choice == "8":
            section("Per-Mechanic Statistics")
            stats = admin.report_per_mechanic()
            if not stats:
                info("No data yet.")
            else:
                print(tabulate(
                    [[s["name"], s["total"], s["completed"],
                      s["avg_rating"] or "—"] for s in stats],
                    headers=["Mechanic", "Assigned", "Completed", "Avg Rating"],
                    tablefmt="rounded_outline",
                ))

        # ── [0] Logout ────────────────────────────────────────────────────
        elif choice == "0":
            ok("Logged out.")
            break
        else:
            info("Invalid choice – try again.")