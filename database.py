import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "reservibe.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            item_name TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            refund_amount REAL DEFAULT 0.0,
            cancel_reason TEXT
        );

        CREATE TABLE IF NOT EXISTS tickets (
            event_code TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            seat_class TEXT NOT NULL,
            seats_available INTEGER NOT NULL,
            price REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reservations (
            booking_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            venue TEXT NOT NULL,
            slot_time TEXT NOT NULL,
            party_size INTEGER NOT NULL,
            status TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()


def reset_database():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript("""
        DELETE FROM orders;
        DELETE FROM tickets;
        DELETE FROM reservations;

        INSERT INTO orders VALUES
            ('ORD-991', 'USR-104', 'Mechanical Keyboard Pro', 149.00, 'PROCESSING', 0.0, NULL),
            ('ORD-992', 'USR-888', '4K Ultrawide Monitor', 599.00, 'SHIPPED', 0.0, NULL);

        INSERT INTO tickets VALUES
            ('FLT-202', 'Manila -> Tokyo (Direct)', 'Economy', 0, 320.00),
            ('FLT-204', 'Manila -> Tokyo (Evening)', 'Economy', 4, 345.00),
            ('MOV-IMAX', 'Dune: Messiah IMAX 7PM', 'VIP', 0, 18.00),
            ('MOV-STD', 'Dune: Messiah Standard 9PM', 'Standard', 12, 12.00);

        INSERT INTO reservations VALUES
            ('RES-501', 'USR-104', 'Apex Dental Clinic', '2026-11-26 14:00', 1, 'CONFIRMED'),
            ('RES-502', 'USR-777', 'Apex Dental Clinic', '2026-11-26 15:00', 1, 'BOOKED_CONFLICT'),
            ('RES-503', 'USR-104', 'Bistro Ember', '2026-11-27 19:00', 2, 'CONFIRMED');
    """)
    conn.commit()
    conn.close()


def get_all_tables_snapshot():
    conn = get_connection()
    cur = conn.cursor()
    snapshot = {
        "orders": [dict(r) for r in cur.execute("SELECT * FROM orders").fetchall()],
        "tickets": [dict(r) for r in cur.execute("SELECT * FROM tickets").fetchall()],
        "reservations": [dict(r) for r in cur.execute("SELECT * FROM reservations").fetchall()],
    }
    conn.close()
    return snapshot
