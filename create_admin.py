"""
Secure Administrator Provisioning CLI for InfraMitra.
Allows creating or resetting administrator accounts securely without hardcoding credentials in source code.
"""

import sys
import argparse
import getpass
from config import Config
from database import init_db, create_admin_user, get_db
from werkzeug.security import generate_password_hash

def provision_admin(username, password, role="admin"):
    init_db()
    username = username.strip().lower()
    
    conn = get_db()
    existing = conn.execute("SELECT id FROM admin_users WHERE username = ?", (username,)).fetchone()
    
    if existing:
        # Update existing user's password securely
        new_hash = generate_password_hash(password)
        conn.execute("UPDATE admin_users SET password_hash = ?, role = ? WHERE username = ?", (new_hash, role, username))
        conn.commit()
        conn.close()
        print(f"[SUCCESS] Updated password for administrator '{username}'.")
    else:
        conn.close()
        created = create_admin_user(username, password, role=role)
        if created:
            print(f"[SUCCESS] Created new administrator '{username}'.")
        else:
            print(f"[ERROR] Could not create administrator '{username}'.")
            return False
    return True

def main():
    parser = argparse.ArgumentParser(description="InfraMitra Admin Account Provisioning Tool")
    parser.add_argument("--username", "-u", help="Admin username")
    parser.add_argument("--password", "-p", help="Admin password (leave blank for interactive prompt)")
    parser.add_argument("--role", "-r", default="admin", help="User role (default: admin)")

    args = parser.parse_args()

    username = args.username
    if not username:
        username = input("Enter admin username: ").strip()

    if not username:
        print("[ERROR] Username cannot be empty.")
        sys.exit(1)

    password = args.password
    if not password:
        password = getpass.getpass("Enter admin password: ")
        confirm_pass = getpass.getpass("Confirm admin password: ")
        if password != confirm_pass:
            print("[ERROR] Passwords do not match.")
            sys.exit(1)

    if len(password) < 8:
        print("[WARNING] Password is shorter than 8 characters. Consider using a stronger password.")

    success = provision_admin(username, password, role=args.role)
    if not success:
        sys.exit(1)

if __name__ == "__main__":
    main()
