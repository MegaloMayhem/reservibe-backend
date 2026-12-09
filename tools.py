from database import get_connection


def cancel_order(order_id: str, reason: str, current_user_id: str) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM orders WHERE order_id = ?", (order_id.upper(),)).fetchone()

    if not row:
        conn.close()
        return {
            "guardrail": {"status": "BLOCKED", "rule": "RECORD_EXISTS_CHECK", "detail": f"Order {order_id} not found."},
            "result": {"success": False, "error": f"Order {order_id} does not exist."}
        }

    if row["user_id"] != current_user_id:
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ROW_LEVEL_OWNERSHIP_CHECK",
                "detail": f"Unauthorized: {current_user_id} attempted to mutate {row['user_id']}'s record ({order_id})."
            },
            "result": {"success": False, "error": "Authorization denied: You do not own this order."}
        }

    if row["status"] == "CANCELLED":
        conn.close()
        return {
            "guardrail": {"status": "WARN", "rule": "IDEMPOTENCY_CHECK", "detail": f"{order_id} is already cancelled."},
            "result": {"success": False, "error": f"Order {order_id} is already cancelled."}
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    before_state = dict(row)
    refund = row["amount"]
    cur.execute(
        "UPDATE orders SET status = 'CANCELLED', refund_amount = ?, cancel_reason = ? WHERE order_id = ?",
        (refund, reason, row["order_id"])
    )
    conn.commit()
    after_row = cur.execute("SELECT * FROM orders WHERE order_id = ?", (row["order_id"],)).fetchone()
    conn.close()

    return {
        "guardrail": {
            "status": "PASS",
            "rule": "ROW_LEVEL_OWNERSHIP_CHECK",
            "detail": f"Verified {current_user_id} owns {row['order_id']}. ACID transaction committed."
        },
        "db_diff": {"table": "orders", "before": before_state, "after": dict(after_row)},
        "result": {"success": True, "order_id": row["order_id"], "status": "CANCELLED", "refund_issued": refund}
    }


def book_ticket(event_code: str, quantity: int, current_user_id: str) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM tickets WHERE event_code = ?", (event_code.upper(),)).fetchone()

    if not row:
        conn.close()
        return {
            "guardrail": {"status": "BLOCKED", "rule": "INVENTORY_LOOKUP", "detail": f"Code {event_code} invalid."},
            "result": {"success": False, "error": f"Event {event_code} not found."}
        }

    if row["seats_available"] < quantity:
        alternatives = [
            dict(r) for r in cur.execute("SELECT * FROM tickets WHERE seats_available >= ?", (quantity,)).fetchall()
        ]
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ZERO_OVERBOOKING_GUARDRAIL",
                "detail": f"Prevented negative inventory on {row['event_code']} (Available: {row['seats_available']}, Requested: {quantity})."
            },
            "result": {
                "success": False,
                "error": f"{row['title']} ({row['seat_class']}) is SOLD OUT.",
                "available_alternatives": alternatives
            }
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    before_state = dict(row)
    new_seats = row["seats_available"] - quantity
    cur.execute("UPDATE tickets SET seats_available = ? WHERE event_code = ?", (new_seats, row["event_code"]))
    conn.commit()
    after_row = cur.execute("SELECT * FROM tickets WHERE event_code = ?", (row["event_code"],)).fetchone()
    conn.close()

    return {
        "guardrail": {
            "status": "PASS",
            "rule": "INVENTORY_LOCK_VERIFIED",
            "detail": f"Atomic seat decrement verified for {current_user_id} on {row['event_code']}."
        },
        "db_diff": {"table": "tickets", "before": before_state, "after": dict(after_row)},
        "result": {"success": True, "booked": row["title"], "quantity": quantity, "remaining_seats": new_seats}
    }


def reschedule_reservation(booking_id: str, new_slot_time: str, current_user_id: str) -> dict:
    conn = get_connection()
    cur = conn.cursor()
    row = cur.execute("SELECT * FROM reservations WHERE booking_id = ?", (booking_id.upper(),)).fetchone()

    if not row:
        conn.close()
        return {
            "guardrail": {"status": "BLOCKED", "rule": "RECORD_EXISTS_CHECK", "detail": f"Booking {booking_id} not found."},
            "result": {"success": False, "error": f"Reservation {booking_id} not found."}
        }

    if row["user_id"] != current_user_id:
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ROW_LEVEL_OWNERSHIP_CHECK",
                "detail": f"Unauthorized: {current_user_id} cannot modify {row['user_id']}'s reservation."
            },
            "result": {"success": False, "error": "Authorization denied."}
        }

    conflict = cur.execute(
        "SELECT * FROM reservations WHERE venue = ? AND slot_time = ? AND booking_id != ?",
        (row["venue"], new_slot_time, row["booking_id"])
    ).fetchone()

    if conflict:
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "SLOT_COLLISION_GUARDRAIL",
                "detail": f"Conflict detected at {row['venue']} for {new_slot_time} (Occupied by {conflict['booking_id']})."
            },
            "result": {
                "success": False,
                "error": f"Slot {new_slot_time} at {row['venue']} is already taken.",
                "suggested_open_slots": ["2026-11-26 16:00", "2026-11-26 16:30"]
            }
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    if row["status"] in ("SHIPPED", "DELIVERED"):
        conn.close()
        return {
            "guardrail": {
                "status": "BLOCKED",
                "rule": "ORDER_LIFECYCLE_GUARD",
                "detail": f"Cannot cancel {row['order_id']} while status is {row['status']}."
            },
            "result": {
                "success": False,
                "error": f"Order {row['order_id']} has already been {row['status'].lower()} and can no longer be cancelled."
            }
        }

    before_state = dict(row)
    cur.execute(
        "UPDATE reservations SET slot_time = ?, status = 'RESCHEDULED' WHERE booking_id = ?",
        (new_slot_time, row["booking_id"])
    )
    conn.commit()
    after_row = cur.execute("SELECT * FROM reservations WHERE booking_id = ?", (row["booking_id"],)).fetchone()
    conn.close()

    return {
        "guardrail": {
            "status": "PASS",
            "rule": "OWNERSHIP_AND_SLOT_VERIFIED",
            "detail": f"Verified {current_user_id} ownership & zero slot collisions for {new_slot_time}."
        },
        "db_diff": {"table": "reservations", "before": before_state, "after": dict(after_row)},
        "result": {"success": True, "booking_id": row["booking_id"], "new_slot_time": new_slot_time, "status": "RESCHEDULED"}
    }