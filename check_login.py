"""
Quick diagnostic: lists every user in the local database and tests the
known demo passwords against them, so we can see exactly what's wrong.
Run with: python check_login.py
"""
from app import create_app
from app.models import User

app = create_app()

DEMO_PASSWORDS = {
    "admin": "admin123",
    "coordinator": "coord123",
    "supervisor": "super123",
    "technician": "tech123",
}

with app.app_context():
    users = User.query.all()
    if not users:
        print("NO USERS FOUND in the database.")
        print("This means seed.py either wasn't run, or ran against a different .db file.")
        print("Fix: run  python seed.py")
    else:
        print(f"Found {len(users)} user(s) in the database:\n")
        for u in users:
            expected_pw = DEMO_PASSWORDS.get(u.username)
            check_result = "N/A (not a known demo user)"
            if expected_pw:
                check_result = "PASSES" if u.check_password(expected_pw) else "FAILS"
            print(f"  username={u.username!r}  role={u.role}  active={u.active}  "
                  f"password-check against expected demo password: {check_result}")
