"""Database and permission rules. Every write checks who is asking."""
import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import contextmanager
from datetime import datetime

DB = os.environ.get("GP_DB", "gp_portal.db")
CATEGORIES = ["Water Supply", "Drainage Blockage", "Road Damage", "Street Light",
              "Garbage Collection", "Tree Cutting / Plantation",
              "Public Works (Katta/Culvert)"]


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
        con.execute("INSERT OR IGNORE INTO panchayats (name) VALUES ('Huliyurdurga')")
        # The first admin comes from an environment variable, never from the code.
        password = os.environ.get("ADMIN_PASSWORD")
        if password:
            con.execute("INSERT OR IGNORE INTO users (username,password,role) "
                        "VALUES ('admin',?,'admin')", (hash_password(password),))


def create_user(actor, username, password, role, panchayat_id=None):
    """Anyone may register as a citizen. Only the admin creates staff."""
    if role != "citizen" and (not actor or actor["role"] != "admin"):
        raise PermissionError("Only the admin can create staff accounts.")
    username = username.strip().lower()
    if len(username) < 3 or len(password) < 8:
        raise ValueError("Username needs 3+ characters and password 8+.")
    try:
        with connect() as con:
            con.execute("INSERT INTO users (username,password,role,panchayat_id) "
                        "VALUES (?,?,?,?)",
                        (username, hash_password(password), role, panchayat_id))
    except sqlite3.IntegrityError:
        raise ValueError("That username is already taken.")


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
        raise PermissionError("Admin only.")
    if not name.strip():
        raise ValueError("Enter a name.")
    with connect() as con:
        con.execute("INSERT OR IGNORE INTO panchayats (name) VALUES (?)", (name.strip(),))


def add_complaint(actor, panchayat_id, category, ward, description):
    if actor["role"] != "citizen":
        raise PermissionError("Only citizens can report problems.")
    if not ward.strip():
        raise ValueError("Ward / area is required.")
    with connect() as con:
        while True:
            ticket = f"GP-{secrets.randbelow(900000) + 100000}"
            if not con.execute("SELECT 1 FROM complaints WHERE id=?", (ticket,)).fetchone():
                break
        con.execute("INSERT INTO complaints VALUES (?,?,?,NULL,?,?,?,'Received',?)",
                    (ticket, panchayat_id, actor["id"], category, ward.strip(),
                     description.strip(), now()))
        _log(con, ticket, "Received", actor, "Complaint registered.")
    return ticket


def _log(con, ticket, status, actor, note):
    con.execute("INSERT INTO history (complaint_id,status,by_user,at,note) "
                "VALUES (?,?,?,?,?)", (ticket, status, actor["username"], now(), note))


def assign(actor, ticket, worker_id, note=""):
    if actor["role"] != "admin":
        raise PermissionError("Only the admin can assign work.")
    with connect() as con:
        ok = con.execute(
            "UPDATE complaints SET worker_id=?, status='Assigned' "
            "WHERE id=? AND status IN ('Received','Assigned') AND EXISTS "
            "(SELECT 1 FROM users u WHERE u.id=? AND u.role='worker' "
            " AND u.panchayat_id=complaints.panchayat_id)",
            (worker_id, ticket, worker_id)).rowcount
        if not ok:
            raise ValueError("This complaint cannot be assigned to that worker.")
        _log(con, ticket, "Assigned", actor, note.strip())


NEXT = {"Assigned": "In Progress", "In Progress": "Resolved"}


def advance(actor, ticket, note=""):
    """Assigned -> In Progress -> Resolved, by the assigned worker or the admin."""
    if actor["role"] not in ("admin", "worker"):
        raise PermissionError("Only the admin or worker can change progress.")
    with connect() as con:
        c = con.execute("SELECT * FROM complaints WHERE id=?", (ticket,)).fetchone()
        if not c or (actor["role"] == "worker" and c["worker_id"] != actor["id"]):
            raise PermissionError("This work is not assigned to you.")
        if c["status"] not in NEXT:
            raise ValueError("This complaint cannot move forward.")
        new = NEXT[c["status"]]
        ok = con.execute("UPDATE complaints SET status=? WHERE id=? AND status=?",
                         (new, ticket, c["status"])).rowcount
        if not ok:
            raise ValueError("Someone else just updated this. Refresh the page.")
        _log(con, ticket, new, actor, note.strip())


def add_remark(actor, ticket, note):
    """Officers can comment on their own panchayat but cannot change status."""
    if actor["role"] != "officer":
        raise PermissionError("Officer only.")
    if not note.strip():
        raise ValueError("Write a remark first.")
    with connect() as con:
        c = con.execute("SELECT * FROM complaints WHERE id=? AND panchayat_id=?",
                        (ticket, actor["panchayat_id"])).fetchone()
        if not c:
            raise PermissionError("Not your panchayat.")
        _log(con, ticket, c["status"], actor, "Officer remark: " + note.strip())


def complaints(where="1=1", args=()):
    # `where` is always a fixed string written in our code, never user input.
    return query(
        "SELECT c.*, p.name AS panchayat, u.username AS citizen, w.username AS worker "
        "FROM complaints c JOIN panchayats p ON p.id=c.panchayat_id "
        "JOIN users u ON u.id=c.citizen_id LEFT JOIN users w ON w.id=c.worker_id "
        f"WHERE {where} ORDER BY c.rowid DESC", args)
