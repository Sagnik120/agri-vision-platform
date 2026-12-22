import sqlite3
import uuid

from src.zone3_memory.db import farm_memory
from src.zone3_memory.db.pin_hash import hash_pin, verify_pin


def _get_conn():
    farm_memory.DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(farm_memory.DEFAULT_DB_PATH)


def signup(phone: str, pin: str, name: str) -> str:
    """Create a new farmer and return their farmer_id. The PIN is stored as a salted PBKDF2 hash."""
    conn = _get_conn()
    try:
        c = conn.cursor()
        c.execute("SELECT farm_id FROM farm WHERE phone = ?", (phone,))
        if c.fetchone():
            raise ValueError("Phone number already registered")
        farmer_id = str(uuid.uuid4())
        c.execute(
            "INSERT INTO farm (farm_id, phone, pin, farmer_name) VALUES (?, ?, ?, ?)",
            (farmer_id, phone, hash_pin(pin), name),
        )
        conn.commit()
        return farmer_id
    finally:
        conn.close()


def login(phone: str, pin: str) -> str | None:
    """Return farmer_id if credentials are correct, else None.

    Accounts created earlier stored sha256(pin) or the raw PIN; those still verify once and are
    upgraded in place to the salted hash.
    """
    conn = _get_conn()
    try:
        c = conn.cursor()
        c.execute("SELECT farm_id, pin FROM farm WHERE phone = ?", (phone,))
        row = c.fetchone()
        if not row:
            return None
        ok, needs_rehash = verify_pin(pin, row[1])
        if not ok:
            return None
        if needs_rehash:
            c.execute("UPDATE farm SET pin = ? WHERE farm_id = ?", (hash_pin(pin), row[0]))
            conn.commit()
        return row[0]
    finally:
        conn.close()


def get_farmer_name(farm_id: str) -> str:
    """Fetch the farmer's name by farm_id."""
    conn = _get_conn()
    try:
        c = conn.cursor()
        c.execute("SELECT farmer_name FROM farm WHERE farm_id = ?", (farm_id,))
        row = c.fetchone()
        return row[0] if row else "Unknown Farmer"
    finally:
        conn.close()
