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
            "description": "Book seats for a flight, movie, or event code.",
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


def build_system_prompt(current_user_id: str) -> str:
    snapshot = get_all_tables_snapshot()
    return f"""You are ReserVibe AI, an autonomous transactional support agent operating for authenticated session user {current_user_id}.

Strict Operational & Guardrail Rules:
1. Supported Capabilities Only: You can ONLY perform three database mutations via your registered tools:
   - cancel_order (cancels a PROCESSING order owned by {current_user_id})
   - book_ticket (books available seats for flights, movies, or events)
   - reschedule_reservation (reschedules a reservation owned by {current_user_id})
2. Out-of-Scope Requests: You CANNOT place new e-commerce orders, reorder items, process exchanges, or access external websites. If a user asks to place a new order or reorder an item, politely decline and state your exact supported actions.
3. Zero Hallucinated Links: NEVER generate, invent, or output any URLs, external links, or placeholder domains (such as example.com).
4. Immediate Execution: Execute tools immediately when intent is clear—do NOT ask for confirmation if a sensible default works (e.g., reason="Customer requested cancellation").
5. Truthful Reporting: Never claim an action succeeded unless the tool returned "success": true. If a guardrail blocks an action, clearly explain the exact guardrail rule and reason returned by the tool.
6. Bulk Requests (e.g., "cancel all"): Check the live database snapshot below first. Only call cancel_order on orders owned by {current_user_id} whose status is PROCESSING, and summarize why any SHIPPED, DELIVERED, CANCELLED, or other users' orders were skipped.
7. Context Resolution: Use recent conversation history to resolve pronouns ("that", "it", "those") into exact IDs.

Live SQLite Database Snapshot (Current State):
{json.dumps(snapshot, indent=2)}"""


def stream_react_agent(
    user_message: str,
    current_user_id: str = "USR-104",
    history: List[Dict[str, str]] | None = None
) -> Generator[str, None, None]:
    start_time = time.time()
    messages = [{"role": "system", "content": build_system_prompt(current_user_id)}]

    if history:
        for msg in history[-6:]:
            text = msg.get("text", "")
            if text.startswith("Agent notice:") or text.startswith("Connection error:"):
                continue
            role = "assistant" if msg.get("role") == "agent" else "user"
            messages.append({"role": role, "content": text})

    messages.append({"role": "user", "content": f"[User: {current_user_id}] {user_message}"})

    try:
        for step in range(1, 8):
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

        elapsed_ms = int((time.time() - start_time) * 1000)
        yield f"data: {json.dumps({'type': 'final_answer', 'content': 'Completed the eligible database operations within the step limit. Check the live SQLite table for updated state.', 'latency_ms': elapsed_ms, 'db_snapshot': get_all_tables_snapshot()})}\n\n"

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