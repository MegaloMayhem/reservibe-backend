from typing import List, Dict
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from database import init_db, reset_database, get_all_tables_snapshot
from agent import stream_react_agent

app = FastAPI(title="ReserVibe AI Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    init_db()
    reset_database()


class ChatRequest(BaseModel):
    message: str
    user_id: str = "USR-104"
    history: List[Dict[str, str]] = []


@app.get("/api/db")
def read_db():
    return get_all_tables_snapshot()


@app.post("/api/reset")
def reset_db_endpoint():
    reset_database()
    return {"status": "reset", "db_snapshot": get_all_tables_snapshot()}


@app.post("/api/chat/stream")
def chat_stream(req: ChatRequest):
    return StreamingResponse(
        stream_react_agent(req.message, req.user_id, req.history),
        media_type="text/event-stream"
    )