"""Database and permission rules. Every write checks who is asking."""
import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime

from places import PANCHAYATS

DB = os.environ.get("GP_DB", "gp_portal.db")
CATEGORIES = ["ನೀರು ಪೂರೈಕೆ", "ಚರಂಡಿ ಕಟ್ಟಿಕೊಂಡಿದೆ", "ರಸ್ತೆ ಹಾನಿ", "ಬೀದಿ ದೀಪ",
              "ಕಸ ಸಂಗ್ರಹಣೆ", "ಮರ ಕಡಿಯುವುದು / ಗಿಡ ನೆಡುವುದು",
              "ಸಾರ್ವಜನಿಕ ಕಾಮಗಾರಿ (ಕಟ್ಟೆ / ಮೋರಿ)"]


@contextmanager
def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    try:
        with con:  # commits, or rolls back on error
            yield con
    finally:
        con.close()


def query(sql, args=()):
    with connect() as con:
        return [dict(r) for r in con.execute(sql, args)]


def now():
    return datetime.now().strftime("%d-%m-%Y %H:%M")


def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), 200_000)
    return f"{salt}${digest.hex()}"


def init_db():
    with connect() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS panchayats (
          id INTEGER PRIMARY KEY, name TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL,
          password TEXT NOT NULL,
          role TEXT NOT NULL CHECK (role IN ('admin','officer','worker','citizen')),
          panchayat_id INTEGER REFERENCES panchayats(id));
        CREATE TABLE IF NOT EXISTS complaints (
          id TEXT PRIMARY KEY,
          panchayat_id INTEGER NOT NULL REFERENCES panchayats(id),
          citizen_id INTEGER NOT NULL REFERENCES users(id),
          worker_id INTEGER REFERENCES users(id),
          category TEXT, ward TEXT, description TEXT,
          status TEXT NOT NULL, created_at TEXT);
        CREATE TABLE IF NOT EXISTS history (
          id INTEGER PRIMARY KEY,
          complaint_id TEXT REFERENCES complaints(id) ON DELETE CASCADE,
          status TEXT, by_user TEXT, at TEXT, note TEXT);
        """)
        con.executemany("INSERT OR IGNORE INTO panchayats (name) VALUES (?)",
                        [(name,) for name in PANCHAYATS])
        # The first admin comes from an environment variable, never from the code.
        password = os.environ.get("ADMIN_PASSWORD")
        if password:
            con.execute("INSERT OR IGNORE INTO users (username,password,role) "
                        "VALUES ('admin',?,'admin')", (hash_password(password),))


def create_user(actor, username, password, role, panchayat_id=None):
    """Anyone may register as a citizen. Only the admin creates staff."""
    if role != "citizen" and (not actor or actor["role"] != "admin"):
        raise PermissionError("ಸಿಬ್ಬಂದಿ ಖಾತೆಯನ್ನು ನಿರ್ವಾಹಕರು ಮಾತ್ರ ರಚಿಸಬಹುದು.")
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 8:
        raise ValueError("ಬಳಕೆದಾರ ಹೆಸರು ಕನಿಷ್ಠ 3 ಮತ್ತು ಗುಪ್ತಪದ ಕನಿಷ್ಠ 8 ಅಕ್ಷರ ಇರಬೇಕು.")
    try:
        with connect() as con:
            con.execute("INSERT INTO users (username,password,role,panchayat_id) "
                        "VALUES (?,?,?,?)",
                        (username, hash_password(password), role, panchayat_id))
    except sqlite3.IntegrityError:
        raise ValueError("ಈ ಬಳಕೆದಾರ ಹೆಸರು ಈಗಾಗಲೇ ಬಳಕೆಯಲ್ಲಿದೆ.")


def login(username, password, role):
    rows = query("SELECT * FROM users WHERE username=? AND role=?",
                 (username.strip().lower(), role))
    if rows:
        salt = rows[0]["password"].split("$")[0]
        if hmac.compare_digest(rows[0]["password"], hash_password(password, salt)):
            user = rows[0]
            del user["password"]
            return user
    return None


def add_panchayat(actor, name):
    if actor["role"] != "admin":
        raise PermissionError("ನಿರ್ವಾಹಕರಿಗೆ ಮಾತ್ರ.")
    if not name.strip():
        raise ValueError("ಹೆಸರನ್ನು ನಮೂದಿಸಿ.")
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO panchayats (name) VALUES (?)", (name.strip(),))


def add_complaint(actor, panchayat_id, category, ward, description):
    if actor["role"] != "citizen":
        raise PermissionError("ನಾಗರಿಕರು ಮಾತ್ರ ದೂರು ನೀಡಬಹುದು.")
    if not ward.strip():
        raise ValueError("ವಾರ್ಡ್ / ಪ್ರದೇಶ ಕಡ್ಡಾಯ.")
    with connect() as con:
        while True:
            ticket = f"GP-{secrets.randbelow(900000) + 100000}"
            if not con.execute("SELECT 1 FROM complaints WHERE id=?", (ticket,)).fetchone():
                break
        con.execute("INSERT INTO complaints VALUES (?,?,?,NULL,?,?,?,'Received',?)",
                    (ticket, panchayat_id, actor["id"], category, ward.strip(),
                     description.strip(), now()))
        _log(con, ticket, "Received", actor, "ದೂರು ದಾಖಲಾಗಿದೆ.")
    return ticket


def _log(con, ticket, status, actor, note):
    con.execute("INSERT INTO history (complaint_id,status,by_user,at,note) "
                "VALUES (?,?,?,?,?)", (ticket, status, actor["username"], now(), note))


def assign(actor, ticket, worker_id, note=""):
    if actor["role"] != "admin":
        raise PermissionError("ನಿರ್ವಾಹಕರು ಮಾತ್ರ ಕೆಲಸ ವಹಿಸಬಹುದು.")
    with connect() as con:
        ok = con.execute(
            "UPDATE complaints SET worker_id=?, status='Assigned' "
            "WHERE id=? AND status IN ('Received','Assigned') AND EXISTS "
            "(SELECT 1 FROM users u WHERE u.id=? AND u.role='worker' "
            " AND u.panchayat_id=complaints.panchayat_id)",
            (worker_id, ticket, worker_id)).rowcount
        if not ok:
            raise ValueError("ಈ ದೂರನ್ನು ಆ ಕೆಲಸಗಾರರಿಗೆ ವಹಿಸಲಾಗುವುದಿಲ್ಲ.")
        _log(con, ticket, "Assigned", actor, note.strip())


NEXT = {"Assigned": "In Progress", "In Progress": "Resolved"}


def advance(actor, ticket, note=""):
    """Assigned -> In Progress -> Resolved, by the assigned worker or the admin."""
    if actor["role"] not in ("admin", "worker"):
        raise PermissionError("ನಿರ್ವಾಹಕರು ಅಥವಾ ಕೆಲಸಗಾರರು ಮಾತ್ರ ಪ್ರಗತಿ ಬದಲಿಸಬಹುದು.")
    with connect() as con:
        c = con.execute("SELECT * FROM complaints WHERE id=?", (ticket,)).fetchone()
        if not c or (actor["role"] == "worker" and c["worker_id"] != actor["id"]):
            raise PermissionError("ಈ ಕೆಲಸ ನಿಮಗೆ ವಹಿಸಿಲ್ಲ.")
        if c["status"] not in NEXT:
            raise ValueError("ಈ ದೂರನ್ನು ಮುಂದಿನ ಹಂತಕ್ಕೆ ಸರಿಸಲಾಗುವುದಿಲ್ಲ.")
        new = NEXT[c["status"]]
        ok = con.execute("UPDATE complaints SET status=? WHERE id=? AND status=?",
                         (new, ticket, c["status"])).rowcount
        if not ok:
            raise ValueError("ಬೇರೆಯವರು ಈಗಷ್ಟೇ ಇದನ್ನು ಬದಲಿಸಿದ್ದಾರೆ. ಪುಟವನ್ನು ರಿಫ್ರೆಶ್ ಮಾಡಿ.")
        _log(con, ticket, new, actor, note.strip())


def add_remark(actor, ticket, note):
    """Officers can comment on their own panchayat but cannot change status."""
    if actor["role"] != "officer":
        raise PermissionError("ಅಧಿಕಾರಿಗೆ ಮಾತ್ರ.")
    if not note.strip():
        raise ValueError("ಮೊದಲು ಟಿಪ್ಪಣಿ ಬರೆಯಿರಿ.")
    with connect() as con:
        c = con.execute("SELECT * FROM complaints WHERE id=? AND panchayat_id=?",
                        (ticket, actor["panchayat_id"])).fetchone()
        if not c:
            raise PermissionError("ಇದು ನಿಮ್ಮ ಪಂಚಾಯಿತಿಯ ದೂರು ಅಲ್ಲ.")
        _log(con, ticket, c["status"], actor, "ಅಧಿಕಾರಿಯ ಟಿಪ್ಪಣಿ: " + note.strip())


def complaints(where="1=1", args=()):
    # `where` is always a fixed string written in our code, never user input.
    return query(
        "SELECT c.*, p.name AS panchayat, u.username AS citizen, w.username AS worker "
        "FROM complaints c JOIN panchayats p ON p.id=c.panchayat_id "
        "JOIN users u ON u.id=c.citizen_id LEFT JOIN users w ON w.id=c.worker_id "
        f"WHERE {where} ORDER BY c.rowid DESC", args)
