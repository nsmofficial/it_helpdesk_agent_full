# seed.py
from db import init_db, SessionLocal, User, create_ticket
import datetime

def seed():
    init_db()
    db = SessionLocal()
    # Add users if not present
    users = [
        {"username": "alice", "name": "Alice Kumar", "email": "alice@example.com", "locked": False},
        {"username": "bob", "name": "Bob Sharma", "email": "bob@example.com", "locked": True},
        {"username": "carol", "name": "Carol Patel", "email": "carol@example.com", "locked": False},
    ]
    for u in users:
        if db.get(User, u["username"]) is None:
            user = User(username=u["username"], name=u["name"], email=u["email"], locked=u["locked"])
            db.add(user)
    db.commit()

    # Add a sample ticket if none exists
    existing_ticket = db.query(create_ticket.__globals__['Ticket']).first()
    if existing_ticket is None:
        t = create_ticket(db, "alice", "Laptop not booting", "Laptop shows blank screen at boot", "High")
        print("Created sample ticket:", t.ticket_id)
    else:
        print("Ticket(s) already exist.")
    db.close()

if __name__ == "__main__":
    seed()
