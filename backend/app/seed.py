"""Idempotent two-mode database seeder (`essentials` and `demo`).

Usage:
    python -m app.seed --mode essentials
    python -m app.seed --mode demo
"""

import argparse
import os
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import generate_token, hash_password
from app.db.session import SessionLocal
from app.models.settings import PlatformSettings
from app.models.user import User, UserRole


class SeederConfigurationError(RuntimeError):
    """Raised when required environment credentials are missing."""


def seed_essentials(db: Session, settings: Settings) -> dict[str, int]:
    """Create initial Admin account from env vars and default PlatformSettings."""
    admin_email = (os.getenv("ADMIN_EMAIL") or settings.admin_email).strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD") or settings.admin_password

    if not admin_email:
        raise SeederConfigurationError("ADMIN_EMAIL must be set.")
    if not admin_password:
        raise SeederConfigurationError(
            "ADMIN_PASSWORD is not set. Refusing to seed with a default password."
        )

    created_users = 0
    existing_admin = db.scalar(select(User).where(User.email == admin_email))
    if existing_admin is None:
        admin = User(
            email=admin_email,
            full_name="Platform Administrator",
            password_hash=hash_password(admin_password),
            role=UserRole.ADMIN,
            is_verified=True,
            is_active=True,
        )
        db.add(admin)
        created_users += 1

    created_settings = 0
    if db.get(PlatformSettings, 1) is None:
        db.add(PlatformSettings(id=1))
        created_settings += 1

    db.commit()
    return {"admins_created": created_users, "settings_created": created_settings}


def seed_demo(db: Session, settings: Settings) -> dict[str, int]:
    """Seed essentials plus Phase 1 demo accounts (full problem/test seed lands in Phase 6)."""
    summary = seed_essentials(db, settings)
    demo_password = os.getenv("DEMO_USER_PASSWORD") or generate_token(12)

    demo_accounts = [
        ("judge1@ocj.example.com", "Judge One", UserRole.TEACHER),
        ("judge2@ocj.example.com", "Judge Two", UserRole.TEACHER),
    ] + [(f"student{i}@ocj.example.com", f"Student {i}", UserRole.STUDENT) for i in range(1, 11)]

    created_demo = 0
    for email, full_name, role in demo_accounts:
        if db.scalar(select(User).where(User.email == email)) is None:
            db.add(
                User(
                    email=email,
                    full_name=full_name,
                    password_hash=hash_password(demo_password),
                    role=role,
                    is_verified=True,
                    is_active=True,
                )
            )
            created_demo += 1

    db.commit()
    summary["demo_users_created"] = created_demo
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Seed Online Code Judge database.")
    parser.add_argument(
        "--mode",
        choices=["essentials", "demo"],
        default="essentials",
        help="Seed only essentials (admin + settings) or include demo data.",
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.is_production and args.mode == "demo":
        print("ERROR: Demo seeding is disabled when APP_ENV=production.", file=sys.stderr)
        return 1

    with SessionLocal() as db:
        try:
            result = (
                seed_essentials(db, settings)
                if args.mode == "essentials"
                else seed_demo(db, settings)
            )
        except SeederConfigurationError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1

    print(f"Seed ({args.mode}) complete: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
