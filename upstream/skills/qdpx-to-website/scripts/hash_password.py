#!/usr/bin/env python3
"""hash_password.py — print a $2y$ bcrypt hash for a site.json auth.users entry.

Usage:
    python3 hash_password.py

Reads the password from a hidden prompt (never echoed) and prints only the
hash. The password's exact case is preserved: logins are case-sensitive.
"""
import getpass
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_site import bcrypt_hash  # noqa: E402

if __name__ == "__main__":
    pw = getpass.getpass("Password: ")
    if not pw:
        raise SystemExit("Empty password; no hash printed.")
    print(bcrypt_hash(pw))
