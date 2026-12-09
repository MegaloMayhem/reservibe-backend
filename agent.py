import json
import os
import time
from typing import Generator, List, Dict
from dotenv import load_dotenv
from groq import Groq
from tools import cancel_order, book_ticket, reschedule_reservation
from database import get_all_tables_snapshot

load_dotenv()

client = Groq(api_key=os.getenv("GROQ_API_KEY"))
MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")

SYSTEM_PROMPT = """You are ReserVibe AI, an autonomous transactional support agent for authenticated user USR-104.
Execute tools IMMEDIATELY when the user states an intentâ€”do NOT ask for confirmation or extra details if a sensible default works.
- If cancelling an order and no reason is stated, pass reason="Customer requested cancellation" and call cancel_order immediately.
- Never claim an action succeeded unless the tool returned "success": true.

Catalog reference:
- Orders: ORD-991 (Mechanical Keyboard Pro, $149.00), ORD-992 (4K Ultrawide Monitor, $599.00), ORD-993 (Wireless Ergonomic Mouse, $89.00), ORD-994 (USB-C Thunderbolt Dock, $219.00), ORD-995 (Noise-Cancelling Headphones, $299.00), ORD-996 (Dual Monitor Arm Stand, $129.00), ORD-997 (NVMe 2TB Gen4 SSD, $165.00), ORD-993 (Wireless Ergonomic Mouse, $89.00), ORD-994 (USB-C Thunderbolt Dock, $219.00), ORD-995 (Noise-Cancelling Headphones, $299.00), ORD-996 (Dual Monitor Arm Stand, $129.00), ORD-997 (NVMe 2TB Gen4 SSD, $165.00)
- Flights/Movies/Events: FLT-202 (Manila->Tokyo Direct), FLT-204 (Manila->Tokyo Evening), FLT-305 (Manila->Seoul Morning), FLT-410 (Manila->Singapore Direct), MOV-IMAX (Dune IMAX 7PM), MOV-STD (Dune Standard 9PM), MOV-4DX (Avatar 4DX 8PM), EVT-TECH (AI Systems Summit 2026), EVT-JAZZ (Manila Midnight Jazz Night)
- Reservations: RES-501 (Apex Dental Clinic, 2026-11-26 14:00), RES-503 (Bistro Ember, 2026-11-27 19:00), RES-504 (Kuro Omakase Lounge, 2026-11-28 20:00), RES-505 (Apex Dental Clinic, 2026-11-29 10:30), RES-506 (Solstice Rooftop Grill, 2026-11-29 19:30), RES-507 (Veloce Auto Service Center, 2026-12-01 09:00)

Use recent conversation history to resolve pronouns ("that", "it", "those 4 seats") into exact codes."""

TOOLS_SCHEMA = [
    {
        "type": "function",
        "function": {
            "name": "cancel_order",
            "description": "Cancel an e-commerce order and issue a refund if authorized.",
            "parameters": {
                "type": "object",
                "properties": {
                    "order_id": {"type": "string", "description": "Order ID such as ORD-991"},
                    "reason": {"type": "string", "description": "Customer reason for cancellation"}
                },
                "required": ["order_id", "reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "book_ticket",
            "description": "Book seats for a flight or movie event code.",
            "parameters": {
                "type": "object",
                "properties": {
                    "event_code": {"type": "string", "description": "Event code such as FLT-202, FLT-204, MOV-IMAX, MOV-STD"},
                    "quantity": {"type": "integer", "description": "Number of tickets/seats to book"}
                },
                "required": ["event_code", "quantity"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "reschedule_reservation",
            "description": "Reschedule an existing clinic or restaurant reservation to a new time slot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "booking_id": {"type": "string", "description": "Reservation ID such as RES-501 or RES-503"},
                    "new_slot_time": {"type": "string", "description": "Target timestamp in YYYY-MM-DD HH:MM format"}
                },
                "required": ["booking_id", "new_slot_time"]
            }
        }
    }
]

TOOL_REGISTRY = {
    "cancel_order": cancel_order,
    "book_ticket": book_ticket,
    "reschedule_reservation": reschedule_reservation,
}


def stream_react_agent(
    user_message: str,
    current_user_id: str = "USR-104",
    history: List[Dict[str, str]] | None = None
) -> Generator[str, None, None]:
    start_time = time.time()
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if history:
        for msg in history[-4:]:
            text = msg.get("text", "")
            if text.startswith("Agent notice:") or text.startswith("Connection error:"):
                continue
            role = "assistant" if msg.get("role") == "agent" else "user"
            messages.append({"role": role, "content": text})

    messages.append({"role": "user", "content": f"[User: {current_user_id}] {user_message}"})

    try:
        for step in range(1, 5):
            completion = client.chat.completions.create(
                model=MODEL_NAME,
                messages=messages,
                tools=TOOLS_SCHEMA,
                tool_choice="auto",
                temperature=0.1,
                max_tokens=1024,
                reasoning_effort="low"
            )

            msg = completion.choices[0].message
            reasoning_text = getattr(msg, "reasoning", None) or f"Evaluating transactional intent for {current_user_id}..."
            yield f"data: {json.dumps({'type': 'thought', 'step': step, 'content': reasoning_text[:280]})}\n\n"

            if msg.tool_calls:
                messages.append(msg.model_dump(exclude_none=True))

                for tc in msg.tool_calls:
                    fn_name = tc.function.name
                    fn_args = json.loads(tc.function.arguments or "{}")

                    yield f"data: {json.dumps({'type': 'tool_call', 'step': step, 'tool': fn_name, 'params': fn_args})}\n\n"

                    if fn_name in TOOL_REGISTRY:
                        tool_output = TOOL_REGISTRY[fn_name](**fn_args, current_user_id=current_user_id)

                        yield f"data: {json.dumps({'type': 'guardrail', 'step': step, 'data': tool_output['guardrail']})}\n\n"

                        if "db_diff" in tool_output:
                            yield f"data: {json.dumps({'type': 'db_diff', 'step': step, 'data': tool_output['db_diff']})}\n\n"

                        yield f"data: {json.dumps({'type': 'observation', 'step': step, 'result': tool_output['result'], 'db_snapshot': get_all_tables_snapshot()})}\n\n"

                        messages.append({
                            "role": "tool",
                            "tool_call_id": tc.id,
                            "content": json.dumps(tool_output["result"])
                        })
                continue

            final_text = msg.content or "Action completed."
            elapsed_ms = int((time.time() - start_time) * 1000)
            yield f"data: {json.dumps({'type': 'final_answer', 'content': final_text, 'latency_ms': elapsed_ms, 'db_snapshot': get_all_tables_snapshot()})}\n\n"
            return

    except Exception as e:
        elapsed_ms = int((time.time() - start_time) * 1000)
        yield f"data: {json.dumps({'type': 'final_answer', 'content': f'Agent notice: {str(e)}', 'latency_ms': elapsed_ms, 'db_snapshot': get_all_tables_snapshot()})}\n\n"


def run_react_sync(
    user_message: str,
    current_user_id: str = "USR-104",
    history: List[Dict[str, str]] | None = None
) -> str:
    final_reply = "Request processed."
    for chunk in stream_react_agent(user_message, current_user_id, history):
        if chunk.startswith("data: "):
            payload = json.loads(chunk[6:])
            if payload.get("type") == "final_answer":
                final_reply = payload["content"]
    return final_reply
