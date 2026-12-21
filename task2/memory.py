# Memory: what the agent remembers.
#
#   short term -> the `messages` list in agent.py. One chat, then it is gone.
#   long term  -> leaddesk.db, a small SQLite database (this file):
#       customers -> the CRM. who they are, what they want, lead status, notes
#       quotes    -> every price quote and what happened to it
#       discounts -> every discount the seller approved, edited or rejected
#
# Because of this, a customer who comes back tomorrow is greeted by name,
# and the agent can see what discounts the seller usually allows.

import json
import sqlite3
from datetime import date
from pathlib import Path

DB_FILE = Path(__file__).parent / "leaddesk.db"


def connect():
    connection = sqlite3.connect(DB_FILE)
    connection.row_factory = sqlite3.Row  # rows behave like dicts
    return connection


def setup():
    """Create the three tables the first time the program runs."""
    with connect() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS customers (
            phone     TEXT PRIMARY KEY,
            name      TEXT DEFAULT '',
            city      TEXT DEFAULT '',
            interest  TEXT DEFAULT '',          -- what they want to buy
            budget    INTEGER DEFAULT 0,
            status    TEXT DEFAULT 'new',       -- new / interested / quoted / won / lost
            notes     TEXT DEFAULT '',
            last_seen TEXT DEFAULT ''
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS quotes (
            quote_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            phone        TEXT,
            items        TEXT,                  -- JSON list of the lines
            category     TEXT,
            subtotal     INTEGER,
            discount_pct REAL DEFAULT 0,
            discount     INTEGER DEFAULT 0,
            gst          INTEGER,
            total        INTEGER,
            status       TEXT DEFAULT 'open',   -- open / billed / cancelled
            created_on   TEXT
        )""")
        db.execute("""CREATE TABLE IF NOT EXISTS discounts (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            quote_id    INTEGER,
            category    TEXT,
            asked_pct   REAL,
            given_pct   REAL,
            decided_by  TEXT,                   -- agent / seller
            seller_note TEXT,
            created_on  TEXT
        )""")


# ---------------------------------------------------------------
# customers (the CRM)
# ---------------------------------------------------------------

def get_customer(phone):
    """Read a customer. A phone number we have never seen becomes a new lead."""
    with connect() as db:
        db.execute("INSERT OR IGNORE INTO customers (phone) VALUES (?)", (phone,))
        db.execute("UPDATE customers SET last_seen = ? WHERE phone = ?", (str(date.today()), phone))
        return dict(db.execute("SELECT * FROM customers WHERE phone = ?", (phone,)).fetchone())


def update_customer(phone, field, value):
    if field not in {"name", "city", "interest", "budget", "status"}:
        raise ValueError("cannot change field " + field)
    get_customer(phone)  # makes sure the row exists
    with connect() as db:
        db.execute(f"UPDATE customers SET {field} = ? WHERE phone = ?", (value, phone))


def add_note(phone, note):
    """Keep a dated line about this customer."""
    line = str(date.today()) + ": " + note + "\n"
    with connect() as db:
        db.execute("UPDATE customers SET notes = notes || ? WHERE phone = ?", (line, phone))


def customer_summary(phone):
    """A short text about the customer, for the agent to read."""
    c = get_customer(phone)
    if not c["name"] and not c["interest"]:
        return f"Phone {phone}: a new customer. Nothing known yet."
    lines = [f"Phone {phone}: {c['name'] or 'name unknown'}, city {c['city'] or 'unknown'}",
             f"Interested in: {c['interest'] or 'unknown'}, budget: Rs {c['budget']:,}",
             f"Lead status: {c['status']}"]
    if c["notes"]:
        lines.append("Notes:\n" + c["notes"].strip())
    with connect() as db:
        rows = db.execute("""SELECT quote_id, total, status FROM quotes WHERE phone = ?
                             ORDER BY quote_id DESC LIMIT 3""", (phone,)).fetchall()
    for row in rows:
        lines.append(f"Earlier quote {row['quote_id']}: Rs {row['total']:,} ({row['status']})")
    return "\n".join(lines)


# ---------------------------------------------------------------
# quotes
# ---------------------------------------------------------------

def save_quote(phone, items, category, subtotal, gst, total):
    with connect() as db:
        cursor = db.execute("""INSERT INTO quotes (phone, items, category, subtotal, gst, total, created_on)
                               VALUES (?, ?, ?, ?, ?, ?, ?)""",
                            (phone, json.dumps(items), category, subtotal, gst, total, str(date.today())))
        return cursor.lastrowid


def get_quote(quote_id):
    with connect() as db:
        row = db.execute("SELECT * FROM quotes WHERE quote_id = ?", (quote_id,)).fetchone()
    if not row:
        return None
    quote = dict(row)
    quote["items"] = json.loads(quote["items"])
    return quote


def update_quote(quote_id, **fields):
    """update_quote(3, status='billed') or update_quote(3, discount_pct=5, discount=..., ...)"""
    sets = ", ".join(f"{name} = ?" for name in fields)
    with connect() as db:
        db.execute(f"UPDATE quotes SET {sets} WHERE quote_id = ?", (*fields.values(), quote_id))


# ---------------------------------------------------------------
# discounts: what was asked, what was given, who decided
# ---------------------------------------------------------------

def save_discount(quote_id, category, asked_pct, given_pct, decided_by, seller_note=""):
    with connect() as db:
        db.execute("""INSERT INTO discounts (quote_id, category, asked_pct, given_pct,
                      decided_by, seller_note, created_on) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                   (quote_id, category, asked_pct, given_pct, decided_by, seller_note, str(date.today())))


def discount_history(category):
    """The seller's last decisions for this category, so the agent asks for sensible numbers."""
    with connect() as db:
        rows = db.execute("""SELECT asked_pct, given_pct, seller_note FROM discounts
                             WHERE category = ? AND decided_by = 'seller'
                             ORDER BY id DESC LIMIT 5""", (category,)).fetchall()
    if not rows:
        return f"No seller decisions on {category} discounts yet."
    lines = [f"Seller's last decisions on {category} discounts:"]
    for row in rows:
        lines.append(f"- asked {row['asked_pct']:g}%, seller gave {row['given_pct']:g}%. "
                     f"Note: {row['seller_note'] or '-'}")
    return "\n".join(lines)
