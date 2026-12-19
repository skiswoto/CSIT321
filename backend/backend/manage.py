"""Create an account without exposing a password in shell history.

Windows (from the repo root): ..\\.venv\\Scripts\\python.exe -m backend.manage create-admin
"""

import argparse
import getpass

from fastapi import HTTPException

from backend import auth, store


def main():
    parser = argparse.ArgumentParser(description="Touchstone account administration")
    parser.add_argument("command", choices=["create-admin", "create-user"])
    args = parser.parse_args()
    store.init()
    auth.init()
    name = input("Name: ").strip()
    email = input("Email: ").strip()
    password = getpass.getpass("Password (12 to 128 characters): ")
    if password != getpass.getpass("Confirm password: "):
        parser.exit(1, "Passwords did not match. No account was created.\n")
    try:
        user = auth.create_user(
            name,
            email,
            password,
            "admin" if args.command == "create-admin" else "registered",
        )
    except HTTPException as error:
        parser.exit(1, str(error.detail) + "\n")
    auth.audit("local-cli", "account.created", user["id"], user["role"])
    print(
        f"Created {user['role']} account for {user['email']}. Sign in through the website."
    )


if __name__ == "__main__":
    main()
