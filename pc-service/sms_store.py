import os
import re
import sqlite3
import time

DB_DIR = os.path.expanduser("~/.local/share/phonepchub")
DB_PATH = os.path.join(DB_DIR, "sms.db")


def normalize_number(number):
    return re.sub(r"\D", "", number or "")[-10:]


def get_conn():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=5)
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


def init_db():
    conn = get_conn()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            address TEXT NOT NULL,
            body TEXT NOT NULL,
            direction TEXT NOT NULL,
            ts INTEGER NOT NULL,
            subscription_id INTEGER,
            UNIQUE(address, body, ts, direction)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS pending_sends (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            address TEXT NOT NULL,
            body TEXT NOT NULL,
            subscription_id INTEGER,
            created_ts INTEGER NOT NULL,
            sent INTEGER DEFAULT 0
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS sims (
            subscription_id INTEGER PRIMARY KEY,
            slot_index INTEGER,
            display_name TEXT,
            carrier_name TEXT
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS contacts (
            normalized_number TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            raw_number TEXT NOT NULL
        )
    """)
    conn.commit()
    conn.close()


def insert_message(address, body, direction, ts=None, subscription_id=None):
    ts = ts if ts is not None else int(time.time() * 1000)
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO messages (address, body, direction, ts, subscription_id) VALUES (?, ?, ?, ?, ?)",
            (address, body, direction, ts, subscription_id),
        )
        conn.commit()
    finally:
        conn.close()


def queue_outgoing(address, body, subscription_id=None):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO pending_sends (address, body, subscription_id, created_ts, sent) VALUES (?, ?, ?, ?, 0)",
            (address, body, subscription_id, int(time.time() * 1000)),
        )
        conn.commit()
    finally:
        conn.close()


def get_unsent():
    conn = get_conn()
    try:
        cur = conn.execute("SELECT id, address, body, subscription_id FROM pending_sends WHERE sent = 0")
        return cur.fetchall()
    finally:
        conn.close()


def mark_sent(row_id):
    conn = get_conn()
    try:
        conn.execute("UPDATE pending_sends SET sent = 1 WHERE id = ?", (row_id,))
        conn.commit()
    finally:
        conn.close()


def upsert_sim(subscription_id, slot_index, display_name, carrier_name):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO sims (subscription_id, slot_index, display_name, carrier_name) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(subscription_id) DO UPDATE SET slot_index=excluded.slot_index, "
            "display_name=excluded.display_name, carrier_name=excluded.carrier_name",
            (subscription_id, slot_index, display_name, carrier_name),
        )
        conn.commit()
    finally:
        conn.close()


def upsert_contact(name, raw_number):
    normalized = normalize_number(raw_number)
    if not normalized:
        return
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO contacts (normalized_number, name, raw_number) VALUES (?, ?, ?) "
            "ON CONFLICT(normalized_number) DO UPDATE SET name=excluded.name, raw_number=excluded.raw_number",
            (normalized, name, raw_number),
        )
        conn.commit()
    finally:
        conn.close()


def get_contact_name(address):
    normalized = normalize_number(address)
    if not normalized:
        return None
    conn = get_conn()
    try:
        cur = conn.execute("SELECT name FROM contacts WHERE normalized_number = ?", (normalized,))
        row = cur.fetchone()
        return row[0] if row else None
    finally:
        conn.close()


def get_all_contacts():
    conn = get_conn()
    try:
        cur = conn.execute("SELECT name, raw_number FROM contacts ORDER BY name COLLATE NOCASE ASC")
        return cur.fetchall()
    finally:
        conn.close()
