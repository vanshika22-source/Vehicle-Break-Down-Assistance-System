"""
mechanic.py
===========
Mechanic module – authentication, availability management,
request acceptance/rejection and status updates.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from tabulate import tabulate

from .database import get_conn
from .utils import (
    ValidationError,
    banner, section, ok, err, info,
    prompt, validate_phone, validate_coords, require,
)


# ── Lightweight profile object returned after login ─────────────────────────
@dataclass
class MechanicProfile:
    mechanic_id: int
    name: str
    phone: str
    latitude: float
    longitude: float
    available: bool


# ══════════════════════════════════════════════════════════════════════════════
class Mechanic:
    """
    Represents a logged-in mechanic.

    Responsibilities
    ----------------
    * Self-registration (via Admin.add_mechanic) or this module for direct login
    * Toggle availability (on / off shift)
    * Update GPS location
    * Accept or reject incoming service requests
    * Mark requests as completed
    """

    def __init__(self, profile: MechanicProfile) -> None:
        self.profile = profile

    # ── Authentication ──────────────────────────────────────────────────────
    @classmethod
    def login(cls, phone: str, password: str) -> "Mechanic":
        """
        Authenticate a mechanic by phone + password.

        Raises
        ------
        ValidationError
            If credentials are invalid.
        """
        phone = validate_phone(phone)
        require(password, "Password")
        with get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM mechanics WHERE phone=? AND password=?",
                (phone, password),
            ).fetchone()
        if not row:
            raise ValidationError("Invalid phone number or password.")
        return cls(MechanicProfile(
            mechanic_id=row["id"],
            name=row["name"],
            phone=row["phone"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            available=bool(row["available"]),
        ))

    def refresh(self) -> None:
        """Re-load profile from DB (e.g., after admin changes something)."""
        with get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM mechanics WHERE id=?", (self.profile.mechanic_id,)
            ).fetchone()
        if not row:
            raise ValidationError("Mechanic record no longer exists.")
        self.profile = MechanicProfile(
            mechanic_id=row["id"],
            name=row["name"],
            phone=row["phone"],
            latitude=row["latitude"],
            longitude=row["longitude"],
            available=bool(row["available"]),
        )

    # ── Availability & location ─────────────────────────────────────────────
    def set_availability(self, available: bool) -> None:
        """Toggle online/offline status."""
        with get_conn() as conn:
            conn.execute(
                "UPDATE mechanics SET available=? WHERE id=?",
                (1 if available else 0, self.profile.mechanic_id),
            )
        self.profile.available = available

    def update_location(self, latitude: float, longitude: float) -> None:
        """Update GPS co-ordinates."""
        lat, lon = validate_coords(latitude, longitude)
        with get_conn() as conn:
            conn.execute(
                "UPDATE mechanics SET latitude=?, longitude=? WHERE id=?",
                (lat, lon, self.profile.mechanic_id),
            )
        self.profile.latitude  = lat
        self.profile.longitude = lon

    # ── Requests ────────────────────────────────────────────────────────────
    def my_assignments(self) -> list[dict]:
        """Return all requests assigned to this mechanic."""
        sql = """
            SELECT r.id, u.username, r.issue_type, r.description,
                   r.latitude, r.longitude, r.status, r.created_at
            FROM requests r
            JOIN users u ON u.id = r.user_id
            WHERE r.mechanic_id = ?
            ORDER BY r.id DESC
        """
        with get_conn() as conn:
            rows = conn.execute(sql, (self.profile.mechanic_id,)).fetchall()
        return [dict(r) for r in rows]

    def accept_request(self, request_id: int) -> None:
        """
        Accept an assigned request.

        Sets the status from 'assigned' to 'in_progress'.
        Raises ValidationError if the request is not in 'assigned' state
        or does not belong to this mechanic.
        """
        self._change_status(request_id, from_status="assigned", to_status="in_progress")

    def reject_request(self, request_id: int) -> None:
        """
        Reject a request.

        Returns it to 'pending' and marks this mechanic as available again
        so the admin can reassign.
        """
        with get_conn() as conn:
            req = self._get_my_request(conn, request_id)
            if req["status"] not in ("assigned", "in_progress"):
                raise ValidationError(
                    f"Cannot reject request in status '{req['status']}'."
                )
            conn.execute(
                "UPDATE requests SET mechanic_id=NULL, status='pending' WHERE id=?",
                (request_id,),
            )
            # Make this mechanic available again
            conn.execute(
                "UPDATE mechanics SET available=1 WHERE id=?",
                (self.profile.mechanic_id,),
            )
        self.profile.available = True

    def complete_request(self, request_id: int) -> None:
        """
        Mark a request as completed.

        Also re-enables this mechanic's availability.
        """
        with get_conn() as conn:
            self._get_my_request(conn, request_id)   # ownership check
            conn.execute(
                """UPDATE requests
                   SET status='completed', completed_at=datetime('now')
                   WHERE id=? AND mechanic_id=?""",
                (request_id, self.profile.mechanic_id),
            )
            conn.execute(
                "UPDATE mechanics SET available=1 WHERE id=?",
                (self.profile.mechanic_id,),
            )
        self.profile.available = True

    # ── Private helpers ──────────────────────────────────────────────────────
    def _get_my_request(self, conn, request_id: int):
        row = conn.execute(
            "SELECT * FROM requests WHERE id=? AND mechanic_id=?",
            (request_id, self.profile.mechanic_id),
        ).fetchone()
        if not row:
            raise ValidationError(
                f"Request {request_id} not found or not assigned to you."
            )
        return row

    def _change_status(self, request_id: int, from_status: str, to_status: str) -> None:
        with get_conn() as conn:
            req = self._get_my_request(conn, request_id)
            if req["status"] != from_status:
                raise ValidationError(
                    f"Expected status '{from_status}', found '{req['status']}'."
                )
            conn.execute(
                "UPDATE requests SET status=? WHERE id=?",
                (to_status, request_id),
            )


# ══════════════════════════════════════════════════════════════════════════════
#  Text-menu UI
# ══════════════════════════════════════════════════════════════════════════════
def _mechanic_login_prompt() -> Mechanic:
    section("Mechanic Login")
    phone = prompt("Phone number")
    pwd   = prompt("Password", secret=True)
    return Mechanic.login(phone, pwd)


def mechanic_menu() -> None:
    """Interactive text menu for the Mechanic module."""
    try:
        mech = _mechanic_login_prompt()
    except ValidationError as e:
        err(str(e))
        return

    mech.refresh()
    ok(f"Welcome, {mech.profile.name}!")

    while True:
        avail_str = "✓ Available" if mech.profile.available else "✗ Busy"
        banner(f"Mechanic Dashboard  [{mech.profile.name}]  {avail_str}")
        print("""
    [1] View my assigned requests
    [2] Accept a request
    [3] Reject a request
    [4] Mark request as completed
    [5] Toggle my availability
    [6] Update my location
    [0] Logout
""")
        choice = input("  Choice: ").strip()

        # ── [1] View requests ─────────────────────────────────────────────
        if choice == "1":
            section("My Assigned Requests")
            jobs = mech.my_assignments()
            if not jobs:
                info("No requests assigned to you yet.")
            else:
                print(tabulate(
                    [[j["id"], j["username"], j["issue_type"],
                      j["status"], (j["created_at"] or "")[:16]] for j in jobs],
                    headers=["ID", "User", "Issue", "Status", "Created"],
                    tablefmt="rounded_outline",
                ))

        # ── [2] Accept ────────────────────────────────────────────────────
        elif choice == "2":
            section("Accept Request")
            try:
                rid = int(prompt("Request ID to accept"))
                mech.accept_request(rid)
                ok(f"Request {rid} accepted – status → in_progress.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [3] Reject ────────────────────────────────────────────────────
        elif choice == "3":
            section("Reject Request")
            try:
                rid = int(prompt("Request ID to reject"))
                mech.reject_request(rid)
                ok(f"Request {rid} returned to pending. You are now available again.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [4] Complete ──────────────────────────────────────────────────
        elif choice == "4":
            section("Mark as Completed")
            try:
                rid = int(prompt("Request ID to complete"))
                mech.complete_request(rid)
                ok(f"Request {rid} marked as completed. You are now available again.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [5] Availability ──────────────────────────────────────────────
        elif choice == "5":
            new_avail = not mech.profile.available
            mech.set_availability(new_avail)
            ok(f"Availability set to: {'Available' if new_avail else 'Busy'}.")

        # ── [6] Update location ───────────────────────────────────────────
        elif choice == "6":
            section("Update Location")
            try:
                lat = float(prompt("New latitude"))
                lon = float(prompt("New longitude"))
                mech.update_location(lat, lon)
                ok(f"Location updated → ({lat}, {lon}).")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [0] Logout ────────────────────────────────────────────────────
        elif choice == "0":
            ok("Logged out.")
            break
        else:
            info("Invalid choice – try again.")