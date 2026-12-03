"""Day 9 - bot.py: the Telegram front door for the Pista House team (replaces app.py).

Customers chat with the bot; when an order needs approval the owner gets Approve / Decline buttons.
Run:  python bot.py        (stop with Ctrl + C)
"""
import asyncio
import logging
import os
import uuid

from langgraph.errors import GraphRecursionError
from langgraph.types import Command
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (Application, CallbackQueryHandler, CommandHandler, ContextTypes,
                          MessageHandler, filters)

HERE = os.path.dirname(os.path.abspath(__file__))
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s",
                    handlers=[logging.FileHandler(os.path.join(HERE, "team.log"), encoding="utf-8"),
                              logging.StreamHandler()])
for noisy in ("httpx", "httpcore"):               # hide Telegram's polling noise (and the token in URLs)
    logging.getLogger(noisy).setLevel(logging.WARNING)

from team import graph  # noqa: E402  (tools.py loads .env)
from tools import MENU  # noqa: E402

log = logging.getLogger("team")

try:
    OWNER_CHAT_ID = int(os.environ["OWNER_CHAT_ID"])
except (KeyError, ValueError):
    raise SystemExit("Set OWNER_CHAT_ID in .env (a number). Run the bot once, send /myid from the "
                     "owner's phone, then put that number in .env.")

pending: dict = {}      # thread_id -> customer chat id (kept in memory: lost if the bot restarts)


def run_team(payload, tid):
    config = {"configurable": {"thread_id": tid}, "recursion_limit": 15}
    return graph.invoke(payload, config)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(
        "Hi! I'm the Pista House helper. Ask about cakes, sweets or haleem, or place an order. "
        "Send /menu to see prices.")


async def myid(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(f"Your chat id is {update.effective_chat.id}")


async def menu(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    lines = [f"{item.title()}: Rs {price}" for item, price in MENU.items()]
    await update.message.reply_text("Pista House menu\n" + "\n".join(lines))


async def on_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    text = update.message.text.strip()
    if text.lower().startswith("owner:"):                    # nobody can type their way in
        text = text[6:].strip()
    if chat_id == OWNER_CHAT_ID:                              # the owner is known by chat id
        text = "Owner: " + text
    tid = str(uuid.uuid4())
    log.info("telegram: new request from %s", "owner" if chat_id == OWNER_CHAT_ID else "customer")
    try:
        result = await asyncio.to_thread(run_team, {"message": text, "done": []}, tid)
    except GraphRecursionError:
        await update.message.reply_text("Sorry, that took longer than expected. The owner will reply personally.")
        return
    except Exception:
        log.exception("team error")
        await update.message.reply_text("Sorry, something went wrong. Please try again in a minute.")
        return
    if "__interrupt__" in result:
        o = result["__interrupt__"][0].value["order"]
        pending[tid] = chat_id
        buttons = InlineKeyboardMarkup([[InlineKeyboardButton("Approve", callback_data=f"yes|{tid}"),
                                         InlineKeyboardButton("Decline", callback_data=f"no|{tid}")]])
        await context.bot.send_message(
            OWNER_CHAT_ID,
            f"New order: {o['name']} · {o['qty']} x {o['item']}{' (eggless)' if o['eggless'] else ''}"
            f" · {o['date']} · Rs {o['total']}",
            reply_markup=buttons)
    await update.message.reply_text(result.get("reply", "Thanks! We'll get back to you."))


async def on_button(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    await query.answer()
    if query.from_user.id != OWNER_CHAT_ID:                   # only the owner's taps count
        return
    answer, tid = query.data.split("|")
    customer = pending.pop(tid, None)
    if customer is None:
        await query.edit_message_text("Already handled.")
        return
    try:
        result = await asyncio.to_thread(run_team, Command(resume=answer), tid)
    except Exception:
        log.exception("resume error")
        await query.edit_message_text(query.message.text + "\nSomething went wrong; check team.log.")
        return
    await query.edit_message_text(query.message.text + ("\nApproved" if answer == "yes" else "\nDeclined"))
    await context.bot.send_message(customer, result["reply"])


def main() -> None:
    token = os.environ.get("TELEGRAM_BOT_TOKEN")
    if not token:
        raise SystemExit("Set TELEGRAM_BOT_TOKEN in .env (from @BotFather).")
    app = Application.builder().token(token).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("myid", myid))
    app.add_handler(CommandHandler("menu", menu))
    app.add_handler(CallbackQueryHandler(on_button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_message))
    log.info("bot: polling started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
