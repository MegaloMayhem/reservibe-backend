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
        DELETE FROM reservations; INSERT INTO orders VALUES ('ORD-993','USR-104','Wireless Ergonomic Mouse',89.0,'PROCESSING',0.0,NULL),('ORD-994','USR-104','USB-C Thunderbolt Dock',219.0,'DELIVERED',0.0,NULL),('ORD-995','USR-210','Noise-Cancelling Headphones',299.0,'PROCESSING',0.0,NULL),('ORD-996','USR-315','Dual Monitor Arm Stand',129.0,'CANCELLED',129.0,'Ordered wrong VESA mount size'),('ORD-997','USR-104','NVMe 2TB Gen4 SSD',165.0,'SHIPPED',0.0,NULL); INSERT INTO tickets VALUES ('FLT-305','Manila -> Seoul (Morning)','Economy',7,280.0),('FLT-410','Manila -> Singapore (Direct)','Business',2,540.0),('MOV-4DX','Avatar: Fire & Ash 4DX 8PM','4DX',5,22.0),('EVT-TECH','AI Systems Summit 2026 Pass','General',15,95.0),('EVT-JAZZ','Manila Midnight Jazz Night','VIP',3,60.0); INSERT INTO reservations VALUES ('RES-504','USR-104','Kuro Omakase Lounge','2026-11-28 20:00',4,'CONFIRMED'),('RES-505','USR-210','Apex Dental Clinic','2026-11-29 10:30',1,'CONFIRMED'),('RES-506','USR-315','Solstice Rooftop Grill','2026-11-29 19:30',6,'CONFIRMED'),('RES-507','USR-104','Veloce Auto Service Center','2026-12-01 09:00',1,'CONFIRMED'),('RES-508','USR-888','Bistro Ember','2026-11-27 20:30',2,'BOOKED_CONFLICT');

        INSERT INTO orders VALUES
            ('ORD-991', 'USR-104', 'Mechanical Keyboard Pro', 149.00, 'PROCESSING', 0.0, NULL),
            ('ORD-992', 'USR-888', '4K Ultrawide Monitor', 599.00, 'SHIPPED', 0.0, NULL),
            ('ORD-993', 'USR-104', 'Wireless Ergonomic Mouse', 89.00, 'PROCESSING', 0.0, NULL),
            ('ORD-994', 'USR-104', 'USB-C Thunderbolt Dock', 219.00, 'DELIVERED', 0.0, NULL),
            ('ORD-995', 'USR-210', 'Noise-Cancelling Headphones', 299.00, 'PROCESSING', 0.0, NULL),
            ('ORD-996', 'USR-315', 'Dual Monitor Arm Stand', 129.00, 'CANCELLED', 129.00, 'Ordered wrong VESA mount size'),
            ('ORD-997', 'USR-104', 'NVMe 2TB Gen4 SSD', 165.00, 'SHIPPED', 0.0, NULL);

        INSERT INTO tickets VALUES
            ('FLT-202', 'Manila -> Tokyo (Direct)', 'Economy', 0, 320.00),
            ('FLT-204', 'Manila -> Tokyo (Evening)', 'Economy', 4, 345.00),
            ('FLT-305', 'Manila -> Seoul (Morning)', 'Economy', 7, 280.00),
            ('FLT-410', 'Manila -> Singapore (Direct)', 'Business', 2, 540.00),
            ('MOV-IMAX', 'Dune: Messiah IMAX 7PM', 'VIP', 0, 18.00),
            ('MOV-STD', 'Dune: Messiah Standard 9PM', 'Standard', 12, 12.00),
            ('MOV-4DX', 'Avatar: Fire & Ash 4DX 8PM', '4DX', 5, 22.00),
            ('EVT-TECH', 'AI Systems Summit 2026 Pass', 'General', 15, 95.00),
            ('EVT-JAZZ', 'Manila Midnight Jazz Night', 'VIP', 3, 60.00);

        INSERT INTO reservations VALUES
            ('RES-501', 'USR-104', 'Apex Dental Clinic', '2026-11-26 14:00', 1, 'CONFIRMED'),
            ('RES-502', 'USR-777', 'Apex Dental Clinic', '2026-11-26 15:00', 1, 'BOOKED_CONFLICT'),
            ('RES-503', 'USR-104', 'Bistro Ember', '2026-11-27 19:00', 2, 'CONFIRMED'),
            ('RES-504', 'USR-104', 'Kuro Omakase Lounge', '2026-11-28 20:00', 4, 'CONFIRMED'),
            ('RES-505', 'USR-210', 'Apex Dental Clinic', '2026-11-29 10:30', 1, 'CONFIRMED'),
            ('RES-506', 'USR-315', 'Solstice Rooftop Grill', '2026-11-29 19:30', 6, 'CONFIRMED'),
            ('RES-507', 'USR-104', 'Veloce Auto Service Center', '2026-12-01 09:00', 1, 'CONFIRMED'),
            ('RES-508', 'USR-888', 'Bistro Ember', '2026-11-27 20:30', 2, 'BOOKED_CONFLICT');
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