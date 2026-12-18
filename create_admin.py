"""
PhishTrainer - Secure Admin Setup Script
Create a new administrator account or promote an existing user to admin.

Usage:
  Interactive:
    python create_admin.py

  Non-interactive CLI:
    python create_admin.py --name "System Admin" --email "admin@phishtrainer.local" --password "YourStrongPassword"
"""

import sys
import argparse
import getpass
import re
from werkzeug.security import generate_password_hash
from app import create_app
from app.db import get_db_connection

EMAIL_REGEX = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"


def validate_email(email: str) -> bool:
    return bool(re.match(EMAIL_REGEX, email))


def main():
    parser = argparse.ArgumentParser(description="Create or promote an administrator in PhishTrainer.")
    parser.add_argument("--name", help="Full name of the administrator")
    parser.add_argument("--email", help="Email address of the administrator")
    parser.add_argument("--password", help="Password for the administrator account")
    args = parser.parse_args()

    name = args.name
    email = args.email
    password = args.password

    # Interactive mode if arguments are missing
    if not email:
        print("=== PhishTrainer Administrator Setup ===")
        email = input("Enter Admin Email: ").strip().lower()

    email = email.strip().lower()
    if not validate_email(email):
        print("[-] Error: Invalid email format.")
        sys.exit(1)

    app = create_app()
    with app.app_context():
        conn = None
        cursor = None
        try:
            conn = get_db_connection()
            cursor = conn.cursor(dictionary=True)

            # Check if user already exists
            cursor.execute("SELECT user_id, name, email, role, account_status FROM users WHERE email = %s", (email,))
            existing = cursor.fetchone()

            if existing:
                print(f"[!] User with email '{email}' already exists (Current Role: {existing['role']}).")
                if existing["role"] == "admin":
                    print("[*] This account is already an administrator.")
                    return

                confirm = input("Do you want to promote this user to 'admin'? [y/N]: ").strip().lower()
                if confirm == "y":
                    cursor.execute(
                        "UPDATE users SET role = 'admin', account_status = 'active' WHERE user_id = %s",
                        (existing["user_id"],)
                    )
                    conn.commit()
                    print(f"[+] Successfully promoted '{existing['name']}' ({email}) to admin.")
                else:
                    print("[-] Promotion cancelled.")
                return

            # Creating a new admin account
            if not name:
                name = input("Enter Admin Full Name: ").strip()
            if not name:
                print("[-] Error: Name cannot be empty.")
                sys.exit(1)

            if not password:
                password = getpass.getpass("Enter Admin Password (min 8 characters): ")
                confirm_password = getpass.getpass("Confirm Admin Password: ")
                if password != confirm_password:
                    print("[-] Error: Passwords do not match.")
                    sys.exit(1)

            if len(password) < 8:
                print("[-] Error: Password must be at least 8 characters long.")
                sys.exit(1)

            password_hash = generate_password_hash(password)

            # Note: email_verified_at is intentionally left NULL per platform policy
            query = """
                INSERT INTO users (name, email, password_hash, role, account_status, email_verified_at)
                VALUES (%s, %s, %s, 'admin', 'active', NULL)
            """
            cursor.execute(query, (name, email, password_hash))
            conn.commit()
            print(f"[+] Administrator account created successfully for '{name}' ({email}).")

        except Exception as exc:
            print(f"[-] Database error: {exc}")
            sys.exit(1)
        finally:
            if cursor:
                cursor.close()
            if conn and conn.is_connected():
                conn.close()


if __name__ == "__main__":
    main()
