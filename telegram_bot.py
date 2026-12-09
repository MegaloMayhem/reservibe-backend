import os
import asyncio
from collections import defaultdict
from dotenv import load_dotenv
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
from agent import run_react_sync
from database import init_db, reset_database

load_dotenv()
TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")

CHAT_HISTORIES = defaultdict(list)


async def start_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_HISTORIES[update.effective_chat.id].clear()
    await update.message.reply_text(
        "ReserVibe AI Online (Authenticated as USR-104).\n\n"
        "Try:\n"
        "• Cancel order ORD-991\n"
        "• Book 2 seats on flight FLT-202\n"
        "• Reschedule RES-501 to 2026-11-26 15:00\n"
        "• /reset to restore demo database"
    )


async def reset_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    CHAT_HISTORIES[update.effective_chat.id].clear()
    reset_database()
    await update.message.reply_text("Demo SQLite database & chat memory reset.")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_text = update.message.text
    history = CHAT_HISTORIES[chat_id]

    reply = await asyncio.to_thread(run_react_sync, user_text, "USR-104", list(history))

    history.append({"role": "user", "text": user_text})
    history.append({"role": "agent", "text": reply})
    if len(history) > 4:
        CHAT_HISTORIES[chat_id] = history[-4:]

    await update.message.reply_text(reply)


if __name__ == "__main__":
    init_db()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start_cmd))
    app.add_handler(CommandHandler("reset", reset_cmd))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("ReserVibe Telegram Bot polling...")
    app.run_polling()