# tools.py
from db import SessionLocal, User, Ticket, add_log, create_ticket, get_ticket
import datetime
import random
import string

def reset_password(username: str, session_id: str = None):
    db = SessionLocal()
    try:
        user = db.get(User, username)
        if not user:
            result = {"status": "error", "error": "username_not_found"}
            add_log(db, "reset_password", {"username": username}, result, session_id)
            return result

        # generate temp password (not stored in db)
        temp = "T!" + ''.join(random.choices(string.ascii_letters + string.digits, k=10))
        user.last_reset_at = datetime.datetime.utcnow()
        db.commit()
        result = {"status": "ok", "temp_password": temp}
        add_log(db, "reset_password", {"username": username}, result, session_id)
        return result
    finally:
        db.close()

def unlock_account(username: str, session_id: str = None):
    db = SessionLocal()
    try:
        user = db.get(User, username)
        if not user:
            result = {"status": "error", "error": "username_not_found"}
            add_log(db, "unlock_account", {"username": username}, result, session_id)
            return result
        if not user.locked:
            result = {"status": "error", "error": "already_unlocked"}
            add_log(db, "unlock_account", {"username": username}, result, session_id)
            return result
        user.locked = False
        db.commit()
        result = {"status": "ok"}
        add_log(db, "unlock_account", {"username": username}, result, session_id)
        return result
    finally:
        db.close()

def create_ticket_fn(username: str, title: str, description: str, priority: str, session_id: str = None):
    db = SessionLocal()
    try:
        # Validate user exists
        if db.get(User, username) is None:
            result = {"status": "error", "error": "username_not_found"}
            add_log(db, "create_ticket", {"username": username, "title": title}, result, session_id)
            return result
        ticket = create_ticket(db, username, title, description, priority)
        res = {"ticket_id": ticket.ticket_id}
        add_log(db, "create_ticket", {"username": username, "title": title, "priority": priority}, res, session_id)
        return res
    finally:
        db.close()

def get_ticket_status_fn(ticket_id: str, session_id: str = None):
    db = SessionLocal()
    try:
        ticket = db.get(Ticket, ticket_id)
        if not ticket:
            result = {"status": "error", "error": "ticket_not_found"}
            add_log(db, "get_ticket_status", {"ticket_id": ticket_id}, result, session_id)
            return result
        res = {"status": ticket.status, "last_update": ticket.updated_at.isoformat()}
        add_log(db, "get_ticket_status", {"ticket_id": ticket_id}, res, session_id)
        return res
    finally:
        db.close()

def device_diagnostics(asset_id: str, session_id: str = None):
    db = SessionLocal()
    try:
        # Simulated diagnostics: 80% healthy, 20% issues
        if random.random() < 0.8:
            res = {"result": "healthy", "notes": "No hardware issues detected."}
        else:
            res = {"result": "issues_found", "notes": "Disk SMART errors reported; advise hardware replacement."}
        add_log(db, "device_diagnostics", {"asset_id": asset_id}, res, session_id)
        return res
    finally:
        db.close()
