"""Operational commands. Run inside the backend container or a configured virtualenv:

    python -m app.cli create-super-admin --email ops@example.com --full-name "Ops Admin"

The password is prompted for (never passed as an argument, so it stays out of shell history).
"""

import argparse
import asyncio
import getpass
import sys

from sqlalchemy import select

from app.core.database import dispose_engine, get_session_factory
from app.core.permissions import RoleName
from app.core.security import hash_password
from app.modules.auth.models import Role
from app.modules.users.models import User
from app.modules.users.repository import UserRepository

MIN_PASSWORD_LENGTH = 10


async def _create_super_admin(email: str, full_name: str, password: str) -> int:
    normalized = email.strip().lower()
    async with get_session_factory()() as session:
        users = UserRepository(session)
        if await users.email_exists(normalized):
            print(f"A user with email {normalized} already exists.", file=sys.stderr)
            return 1

        role = (await session.execute(select(Role).where(Role.name == RoleName.SUPER_ADMIN))).scalar_one_or_none()
        if role is None:
            print("Role 'super_admin' is missing. Run `alembic upgrade head` first.", file=sys.stderr)
            return 1

        user = User(
            email=normalized,
            password_hash=hash_password(password),
            full_name=full_name.strip(),
            is_active=True,
            failed_login_attempts=0,
        )
        user.roles = [role]
        session.add(user)
        await session.commit()
    await dispose_engine()
    print(f"Created super admin {normalized}.")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    subcommands = parser.add_subparsers(dest="command", required=True)

    admin = subcommands.add_parser("create-super-admin", help="Create a platform administrator account")
    admin.add_argument("--email", required=True)
    admin.add_argument("--full-name", required=True)
    args = parser.parse_args()

    password = getpass.getpass("Password: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.", file=sys.stderr)
        return 1
    if getpass.getpass("Confirm password: ") != password:
        print("Passwords do not match.", file=sys.stderr)
        return 1

    return asyncio.run(_create_super_admin(args.email, args.full_name, password))


if __name__ == "__main__":
    raise SystemExit(main())
