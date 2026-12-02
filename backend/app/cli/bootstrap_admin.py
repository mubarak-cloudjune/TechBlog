"""Create or promote the first administrator.

Usage (from `backend/`)::

    python -m app.cli.bootstrap_admin --email admin@techblog.local --name "Admin"

If the account does not exist yet the command prompts for a password (never
echoed, never stored in shell history). Running it again is safe: the same
account is promoted instead of duplicated, and an existing password is left
untouched.

This command is for local development and demos. It refuses to run in
production; see `app.services.admin_bootstrap_service` for the full policy.
"""

from __future__ import annotations

import argparse
import getpass
import sys

from app.core.config import get_settings
from app.database.connection import SessionLocal
from app.services.admin_bootstrap_service import bootstrap_admin


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Create or promote a TechBlog administrator (development only)."
    )
    parser.add_argument("--email", required=True, help="Administrator email address.")
    parser.add_argument("--name", help="Display name (required for a new account).")
    parser.add_argument(
        "--password",
        help="Password for a new account. Omit to be prompted securely.",
    )
    parser.add_argument(
        "--no-author-profile",
        action="store_true",
        help="Do not create or link an author profile for the administrator.",
    )
    parser.add_argument(
        "--allow-staging",
        action="store_true",
        help="Explicitly allow the command in the staging environment.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    settings = get_settings()

    if settings.environment == "production":
        print(
            "Refusing to bootstrap an administrator in production.",
            file=sys.stderr,
        )
        return 2

    password = args.password
    if password is None:
        # Only prompt when the account might not exist; the service ignores the
        # password for an existing account, so this stays harmless on a re-run.
        password = getpass.getpass("Password for the new administrator: ")
        confirmation = getpass.getpass("Confirm password: ")
        if password != confirmation:
            print("Passwords do not match.", file=sys.stderr)
            return 1

    db = SessionLocal()
    try:
        result = bootstrap_admin(
            db,
            email=args.email,
            name=args.name,
            password=password,
            create_author_profile=not args.no_author_profile,
            allow_staging=args.allow_staging,
            settings=settings,
        )
        db.commit()
    except Exception as exc:  # noqa: BLE001 - CLI boundary: report, never traceback
        db.rollback()
        print(f"Bootstrap failed: {exc}", file=sys.stderr)
        return 1
    finally:
        db.close()

    action = "created" if result.created else ("promoted" if result.promoted else "updated")
    print(f"Administrator {action}: {result.email} ({result.user_id})")
    if result.author_profile_created:
        print(f"Author profile created: {result.author_slug}")
    elif result.author_slug:
        print(f"Author profile already linked: {result.author_slug}")
    print("Sign in through the normal /auth/signin flow. No password was printed.")
    return 0


if __name__ == "__main__":  # pragma: no cover - CLI entry point
    raise SystemExit(main())
