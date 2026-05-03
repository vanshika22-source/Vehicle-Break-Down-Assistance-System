"""
user.py
=======
User module – registration, login, raising breakdown requests,
viewing request status, and submitting feedback.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional

from tabulate import tabulate

from .database import get_conn
from .utils import (
    ISSUE_TYPES, ValidationError,
    banner, section, ok, err, info,
    prompt, choose, require, validate_phone,
    validate_coords, validate_issue, validate_rating,
)


# ── Lightweight account object ───────────────────────────────────────────────
@dataclass
class UserAccount:
    user_id: int
    username: str
    phone: Optional[str]


# ── Lightweight request object ───────────────────────────────────────────────
@dataclass
class Request:
    id: int
    issue_type: str
    status: str
    latitude: float
    longitude: float


# ══════════════════════════════════════════════════════════════════════════════
class User:
    """
    Represents a registered and logged-in user (vehicle owner).

    Responsibilities
    ----------------
    * Register / login
    * Raise a breakdown request with location + issue type
    * View own requests with mechanic details and live status
    * Submit post-service feedback (rating + optional comment)
    """

    def __init__(self, account: UserAccount) -> None:
        self.account = account

    # ── Authentication ──────────────────────────────────────────────────────
    @classmethod
    def register(cls, username: str, password: str, phone: str) -> "User":
        """
        Create a new user account.

        Raises
        ------
        ValidationError
            If the username is already taken or inputs are invalid.
        """
        username = require(username, "Username")
        password = require(password, "Password")
        phone    = validate_phone(phone)

        with get_conn() as conn:
            exists = conn.execute(
                "SELECT 1 FROM users WHERE username=?", (username,)
            ).fetchone()
            if exists:
                raise ValidationError(f"Username '{username}' is already taken.")
            cur = conn.execute(
                "INSERT INTO users(username, password, phone) VALUES (?,?,?)",
                (username, password, phone),
            )
            return cls(UserAccount(user_id=cur.lastrowid,
                                   username=username, phone=phone))

    @classmethod
    def login(cls, username: str, password: str) -> "User":
        """
        Authenticate an existing user.

        Raises
        ------
        ValidationError
            If credentials are invalid.
        """
        require(username, "Username")
        require(password, "Password")
        with get_conn() as conn:
            row = conn.execute(
                "SELECT * FROM users WHERE username=? AND password=?",
                (username, password),
            ).fetchone()
        if not row:
            raise ValidationError("Invalid username or password.")
        return cls(UserAccount(user_id=row["id"],
                               username=row["username"],
                               phone=row["phone"]))

    # ── Requests ─────────────────────────────────────────────────────────────
    def raise_request(
        self,
        issue_type: str,
        latitude: float,
        longitude: float,
        description: Optional[str] = None,
    ) -> Request:
        """
        Submit a new breakdown request.

        Parameters
        ----------
        issue_type   : one of ISSUE_TYPES
        latitude     : user's current GPS latitude
        longitude    : user's current GPS longitude
        description  : optional free-text description

        Returns
        -------
        Request
            The newly created request object.
        """
        validate_issue(issue_type)
        lat, lon = validate_coords(latitude, longitude)

        with get_conn() as conn:
            # One active request at a time
            active = conn.execute(
                """SELECT 1 FROM requests
                   WHERE user_id=? AND status NOT IN ('completed','cancelled')""",
                (self.account.user_id,),
            ).fetchone()
            if active:
                raise ValidationError(
                    "You already have an active request. "
                    "Please wait for it to be completed before raising a new one."
                )
            cur = conn.execute(
                """INSERT INTO requests
                   (user_id, issue_type, description, latitude, longitude, status)
                   VALUES (?, ?, ?, ?, ?, 'pending')""",
                (self.account.user_id, issue_type, description, lat, lon),
            )
            return Request(
                id=cur.lastrowid,
                issue_type=issue_type,
                status="pending",
                latitude=lat,
                longitude=lon,
            )

    def my_requests(self) -> list[dict]:
        """Return all requests belonging to this user with mechanic details."""
        sql = """
            SELECT r.id, r.issue_type, r.description,
                   r.latitude, r.longitude, r.status,
                   r.created_at, r.completed_at,
                   m.name  AS mechanic_name,
                   m.phone AS mechanic_phone
            FROM requests r
            LEFT JOIN mechanics m ON m.id = r.mechanic_id
            WHERE r.user_id = ?
            ORDER BY r.id DESC
        """
        with get_conn() as conn:
            rows = conn.execute(sql, (self.account.user_id,)).fetchall()
        return [dict(r) for r in rows]

    def cancel_request(self, request_id: int) -> None:
        """Cancel a pending request (cannot cancel once assigned)."""
        with get_conn() as conn:
            req = conn.execute(
                "SELECT * FROM requests WHERE id=? AND user_id=?",
                (request_id, self.account.user_id),
            ).fetchone()
            if not req:
                raise ValidationError("Request not found or does not belong to you.")
            if req["status"] != "pending":
                raise ValidationError(
                    f"Cannot cancel a request in status '{req['status']}'."
                )
            conn.execute(
                "UPDATE requests SET status='cancelled' WHERE id=?",
                (request_id,),
            )

    # ── Feedback ─────────────────────────────────────────────────────────────
    def leave_feedback(
        self,
        request_id: int,
        rating: int,
        comment: Optional[str] = None,
    ) -> None:
        """
        Submit feedback for a completed request.

        Raises
        ------
        ValidationError
            If the request is not completed, doesn't belong to this user,
            or feedback already exists.
        """
        validate_rating(rating)
        with get_conn() as conn:
            req = conn.execute(
                "SELECT * FROM requests WHERE id=? AND user_id=?",
                (request_id, self.account.user_id),
            ).fetchone()
            if not req:
                raise ValidationError("Request not found or does not belong to you.")
            if req["status"] != "completed":
                raise ValidationError(
                    "Feedback can only be submitted for completed requests."
                )
            exists = conn.execute(
                "SELECT 1 FROM feedback WHERE request_id=?", (request_id,)
            ).fetchone()
            if exists:
                raise ValidationError("Feedback already submitted for this request.")
            conn.execute(
                "INSERT INTO feedback(request_id, rating, comment) VALUES (?,?,?)",
                (request_id, rating, comment),
            )


# ══════════════════════════════════════════════════════════════════════════════
#  Text-menu UI
# ══════════════════════════════════════════════════════════════════════════════
def _user_login_or_register() -> User:
    section("User – Login or Register")
    print("    [1] Login\n    [2] Register\n    [0] Back")
    ch = input("  Choice: ").strip()

    if ch == "1":
        username = prompt("Username")
        password = prompt("Password", secret=True)
        return User.login(username, password)

    elif ch == "2":
        username = prompt("Choose a username")
        password = prompt("Choose a password", secret=True)
        phone    = prompt("Phone number")
        user = User.register(username, password, phone)
        ok(f"Account created! Welcome, {user.account.username}.")
        return user

    else:
        raise ValidationError("Cancelled.")


def user_menu() -> None:
    """Interactive text menu for the User module."""
    try:
        user = _user_login_or_register()
    except ValidationError as e:
        err(str(e))
        return

    ok(f"Logged in as {user.account.username}.")

    while True:
        banner(f"User Dashboard  [{user.account.username}]")
        print("""
    [1] Raise a breakdown request
    [2] View my requests & mechanic details
    [3] Cancel a pending request
    [4] Leave feedback for a completed request
    [0] Logout
""")
        choice = input("  Choice: ").strip()

        # ── [1] Raise request ─────────────────────────────────────────────
        if choice == "1":
            section("Raise Breakdown Request")
            print("\n  Select issue type:")
            for i, it in enumerate(ISSUE_TYPES, 1):
                print(f"    [{i}] {it}")
            idx = choose(ISSUE_TYPES, "Issue number")
            if idx is None:
                continue
            issue = ISSUE_TYPES[idx - 1]
            try:
                lat  = float(prompt("Your latitude  (e.g. 28.7041)"))
                lon  = float(prompt("Your longitude (e.g. 77.1025)"))
                desc = prompt("Brief description (optional)")
                req  = user.raise_request(issue, lat, lon, desc or None)
                ok(f"Request #{req.id} created – status: pending.")
                info("An admin will assign the nearest available mechanic shortly.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [2] View my requests ──────────────────────────────────────────
        elif choice == "2":
            section("My Requests")
            reqs = user.my_requests()
            if not reqs:
                info("You have no requests yet.")
            else:
                print(tabulate(
                    [
                        [
                            r["id"],
                            r["issue_type"],
                            r["status"],
                            r["mechanic_name"] or "—",
                            r["mechanic_phone"] or "—",
                            (r["created_at"] or "")[:16],
                        ]
                        for r in reqs
                    ],
                    headers=["ID", "Issue", "Status", "Mechanic", "Phone", "Created"],
                    tablefmt="rounded_outline",
                ))

        # ── [3] Cancel ────────────────────────────────────────────────────
        elif choice == "3":
            section("Cancel Request")
            try:
                rid = int(prompt("Request ID to cancel"))
                user.cancel_request(rid)
                ok(f"Request {rid} cancelled.")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [4] Feedback ──────────────────────────────────────────────────
        elif choice == "4":
            section("Leave Feedback")
            try:
                rid     = int(prompt("Request ID"))
                rating  = int(prompt("Rating (1–5)"))
                comment = prompt("Comment (optional)")
                user.leave_feedback(rid, rating, comment or None)
                ok("Feedback submitted. Thank you!")
            except (ValidationError, ValueError) as e:
                err(str(e))

        # ── [0] Logout ────────────────────────────────────────────────────
        elif choice == "0":
            ok("Logged out.")
            break
        else:
            info("Invalid choice – try again.")