"""
utils.py
========
Shared constants, validators, and distance calculation used across modules.
"""

import math
from typing import Optional

# ── Valid issue categories ──────────────────────────────────────────────────
ISSUE_TYPES = [
    "Petrol Shortage",
    "Engine Failure",
    "Tyre Puncture",
    "Battery Dead",
    "Brake Failure",
    "Overheating",
    "Electrical Fault",
    "Other",
]

VALID_STATUSES = {"pending", "assigned", "completed", "cancelled"}


# ── Custom exception ────────────────────────────────────────────────────────
class ValidationError(Exception):
    """Raised when user-supplied data fails validation."""


# ── Input validators ────────────────────────────────────────────────────────
def require(value: str, field: str) -> str:
    """Raise ValidationError if *value* is blank; otherwise return stripped value."""
    if not value or not value.strip():
        raise ValidationError(f"{field} cannot be empty.")
    return value.strip()


def validate_phone(phone: str) -> str:
    """Ensure phone contains only digits (and optional leading +) and is 7-15 chars."""
    p = phone.strip()
    digits = p.lstrip("+")
    if not digits.isdigit() or not (7 <= len(digits) <= 15):
        raise ValidationError(f"'{phone}' is not a valid phone number.")
    return p


def validate_rating(rating: int) -> int:
    if not (1 <= rating <= 5):
        raise ValidationError("Rating must be between 1 and 5.")
    return rating


def validate_coords(lat: float, lon: float) -> tuple[float, float]:
    if not (-90 <= lat <= 90):
        raise ValidationError(f"Latitude {lat} is out of range (-90 to 90).")
    if not (-180 <= lon <= 180):
        raise ValidationError(f"Longitude {lon} is out of range (-180 to 180).")
    return lat, lon


def validate_issue(issue: str) -> str:
    if issue not in ISSUE_TYPES:
        raise ValidationError(
            f"'{issue}' is not a recognised issue type.\n"
            f"Valid options: {', '.join(ISSUE_TYPES)}"
        )
    return issue


# ── Haversine distance ──────────────────────────────────────────────────────
def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Return the great-circle distance in kilometres between two GPS points."""
    R = 6371.0  # Earth's radius in km
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


# ── Pretty-print helpers ────────────────────────────────────────────────────
DIVIDER = "─" * 68
THICK   = "═" * 68


def banner(title: str) -> None:
    print(f"\n{THICK}\n  {title}\n{THICK}")


def section(title: str) -> None:
    print(f"\n{DIVIDER}\n  {title}\n{DIVIDER}")


def ok(msg: str) -> None:
    print(f"  ✔  {msg}")


def err(msg: str) -> None:
    print(f"  ✘  ERROR: {msg}")


def info(msg: str) -> None:
    print(f"  ℹ  {msg}")


def prompt(label: str, secret: bool = False) -> str:
    """Read a line of input (mask with '*' hint for passwords)."""
    hint = " (hidden)" if secret else ""
    return input(f"  {label}{hint}: ").strip()


def choose(options: list[str], label: str = "Enter choice") -> Optional[int]:
    """
    Print a numbered menu and return the 1-based index chosen by the user,
    or None if the user enters 0 / an invalid choice.
    """
    for i, opt in enumerate(options, 1):
        print(f"    [{i}] {opt}")
    raw = input(f"  {label} (0 to cancel): ").strip()
    try:
        idx = int(raw)
        if idx == 0:
            return None
        if 1 <= idx <= len(options):
            return idx
        print("  Out of range.")
        return None
    except ValueError:
        print("  Not a number.")
        return None