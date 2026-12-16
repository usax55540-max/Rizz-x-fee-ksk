import os, json, threading, signal, time
from flask import Flask, request
from telegram import Update, MessageEntity, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (ApplicationBuilder, CommandHandler, MessageHandler,
                           CallbackQueryHandler, ContextTypes, filters)

# ================== CONFIG ==================
BOT_TOKEN = "9048836098:AAFQW6WooJk1DZINF7adjXhN8CeSjBFWEtc"
PORT = int(os.environ.get("PORT", 10000))
DATA_FILE = "bot_data.json"
STOP_SECRET = "Hackerbaby"

EMOJI = {
    "premium": "💎", "deal": "💰", "rate": "📈", "fee": "💵",
    "total": "✅", "chart": "📊", "calculator": "🧩", "welcome": "🚀",
    "user": "👤", "id": "🆔", "admin": "👑", "status": "🏆",
    "warning": "🔴", "online": "🟢", "pointer": "👉",
    "transaction": "🛍", "error": "❌", "escrow": "💼",
}
CUSTOM_ID = {
    "premium": "5427168083074628963", "deal": "4958926882994127612",
    "rate": "5244837092042750681", "fee": "4956601935592424315",
    "total": "6087133294648890399", "chart": "5870930636742595124",
    "calculator": "4958903389523018769", "welcome": "6309917577619445523",
    "user": "5870994129244131212", "id": "5341715473882955310",
    "admin": "6089003761496232797", "status": "5413566144986503832",
    "warning": "5411225014148014586", "online": "5416081784641168838",
    "pointer": "5416117059207572332", "transaction": "6086778246882399112",
    "error": "5210952531676504517", "escrow": "6089140105233044310",
}

JOIN_LINK_DEFAULT = "https://t.me/+USknA02mBMYxZGY1"

def style(text: str) -> str:
    out = []
    for ch in text:
        if 'A' <= ch <= 'Z':
            out.append(chr(0x1D608 + (ord(ch) - ord('A'))))
        elif 'a' <= ch <= 'z':
            out.append(chr(0x1D622 + (ord(ch) - ord('a'))))
        elif '0' <= ch <= '9':
            out.append(chr(0x1D7E2 + (ord(ch) - ord('0'))))
        else:
            out.append(ch)
    return "".join(out)

def u16len(s: str) -> int:
    return len(s.encode("utf-16-le")) // 2

def fmt(n: float) -> str:
    return str(int(n)) if n == int(n) else f"{n:.2f}"

def calc_fee(amount: float) -> float:
    if amount < 100:       return 5.0
    if amount <= 499:      return 10.0
    if amount <= 2000:     return round(amount * 0.025, 2)
    if amount <= 3000:     return round(amount * 0.02, 2)
    return round(amount * 0.015, 2)

def fee_rate_text(amount: float) -> str:
    if amount < 100:       return "Flat ₹5"
    if amount <= 499:      return "Flat ₹10"
    if amount <= 2000:     return "2.5%"
    if amount <= 3000:     return "2%"
    return "1.5%"

def load_data():
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE) as f:
            d = json.load(f)
    else:
        d = {}
    d.setdefault("owner_id", None)
    d.setdefault("join_link", JOIN_LINK_DEFAULT)
    d.setdefault("keywords", {})
    d.setdefault("admins", [])
    return d

def save_data(d):
    with open(DATA_FILE, "w") as f:
        json.dump(d, f)

data = load_data()
pending = {}

def is_owner(uid):
    return data["owner_id"] is not None and uid == data["owner_id"]

def is_admin(uid):
    return is_owner(uid) or uid in data["admins"]

class Builder:
    def __init__(self):
        self.text = ""
        self.entities = []
        self.offset = 0

    def add(self, piece, emoji_key=None):
        if emoji_key:
            self.entities.append(MessageEntity(
                type=MessageEntity.CUSTOM_EMOJI,
                offset=self.offset, length=u16len(EMOJI[emoji_key]),
                custom_emoji_id=CUSTOM_ID[emoji_key]))
        self.text += piece
        self.offset += u16len(piece)
        return self

    def quote(self, start):
        self.entities.append(MessageEntity(
            type=MessageEntity.BLOCKQUOTE, offset=start, length=self.offset - start))
        return self

def build_fee(amount, fee, total):
    b = Builder()

    start = b.offset
    b.add(EMOJI["premium"], "premium").add(style("RIZZ GC FEE")).add(EMOJI["welcome"], "welcome")
    b.quote(start)

    start = b.offset
    b.add(EMOJI["deal"], "deal").add(f"{style('Deal Amount')}: \u20b9{style(fmt(amount))}").add(EMOJI["transaction"], "transaction")
    b.quote(start)

    start = b.offset
    b.add(EMOJI["rate"], "rate").add(f"{style('Fee Rate')}: {style(fee_rate_text(amount))}").add(EMOJI["chart"], "chart")
    b.quote(start)

    start = b.offset
    b.add(EMOJI["pointer"], "pointer").add(f"{style('Fee Charged')}: \u20b9{style(fmt(fee))}").add(EMOJI["calculator"], "calculator")
    b.quote(start)

    start = b.offset
    b.add(EMOJI["online"], "online").add(f"{style('Total To Pay')}: \u20b9{style(fmt(total))}").add(EMOJI["status"], "status")
    b.quote(start)

    start = b.offset
    b.add(EMOJI["warning"], "warning").add(style("Note: If Deal Cancelled! 100% Of The Charge Will Be Deducted."))
    b.quote(start)

    start = b.offset
    b.add(EMOJI["user"], "user").add(style("Deal Always With Rizz Escrow")).add(EMOJI["admin"], "admin")
    b.quote(start)

    start = b.offset
    b.add(style("RG :- @RIZZ_HEREE"))
    b.quote(start)

    return b.text, b.entities

async def fee_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        b = Builder()
        start = b.offset
        b.add(EMOJI["premium"], "premium").add(style("RIZZ GC FEE"))
        b.quote(start)
        start = b.offset
        b.add(EMOJI["calculator"], "calculator").add(f"{style('Usage')}: /fee <amount>")
        b.quote(start)
        await update.message.reply_text(b.text, entities=b.entities)
        return
    try:
        amount = float(ctx.args[0].replace(",", ""))
        if amount <= 0: raise ValueError
    except ValueError:
        b = Builder()
        start = b.offset
        b.add(EMOJI["error"], "error").add(style("Invalid amount. Use /fee <amount>"))
        b.quote(start)
        await update.message.reply_text(b.text, entities=b.entities)
        return
    fee = calc_fee(amount)
    total = round(amount + fee, 2)
    text, entities = build_fee(amount, fee, total)
    await update.message.reply_text(text, entities=entities)

async def start_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if data["owner_id"] is None:
        data["owner_id"] = uid
        save_data(data)
    b = Builder()
    start = b.offset
    b.add(EMOJI["welcome"], "welcome").add(style("Welcome To Rizz Fee Bot"))
    b.quote(start)
    start = b.offset
    b.add(EMOJI["calculator"], "calculator").add(style("Use /fee <amount> to check charges"))
    b.quote(start)
    
    button_text = style("JOIN RIZZ GC")
    kb = InlineKeyboardMarkup([[InlineKeyboardButton(button_text, url=data["join_link"], style="primary")]])
    await update.message.reply_text(b.text, entities=b.entities, reply_markup=kb)

async def owner_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if not is_owner(uid):
        await update.message.reply_text(style("Only the owner can access this panel."))
        return
    b = Builder()
    start = b.offset
    b.add(EMOJI["admin"], "admin").add(style("Owner Panel"))
    b.quote(start)
    start = b.offset
    b.add(EMOJI["status"], "status").add(style("Manage your UPI ID keywords and admins below"))
    b.quote(start)
    kb = InlineKeyboardMarkup([
        [InlineKeyboardButton(style("Add UPI ID"), callback_data="panel_add", style="primary")],
        [InlineKeyboardButton(style("Remove UPI ID"), callback_data="panel_remove", style="danger")],
        [InlineKeyboardButton(style("Add Admin"), callback_data="panel_addadmin", style="primary")],
    ])
    await update.message.reply_text(b.text, entities=b.entities, reply_markup=kb)

async def panel_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    uid = q.from_user.id
    await q.answer()
    if not is_owner(uid):
        await q.edit_message_text(style("Only the owner can do this."))
        return
    if q.data == "panel_add":
        pending[uid] = {"step": "upi"}
        await q.edit_message_text(style("Send the UPI ID you want to add.") + "\n(example: name@bank)")
    elif q.data == "panel_remove":
        if not data["keywords"]:
            await q.edit_message_text(style("No keywords added yet."))
            return
        rows = [[InlineKeyboardButton("/" + kw, callback_data="del_" + kw, style="danger")] for kw in data["keywords"]]
        await q.edit_message_text(style("Select a keyword to remove:"), reply_markup=InlineKeyboardMarkup(rows))
    elif q.data == "panel_addadmin":
        pending[uid] = {"step": "admin_id"}
        await q.edit_message_text(style("Send the Telegram user ID to make admin.") + "\n" + style("They can get their ID from @userinfobot"))
    elif q.data.startswith("del_"):
        kw = q.data[4:]
        if kw in data["keywords"]:
            del data["keywords"][kw]
            save_data(data)
            await q.edit_message_text(style(f"/{kw} removed successfully."))
        else:
            await q.edit_message_text(style("That keyword no longer exists."))

async def owner_text(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if uid not in pending:
        return
    step = pending[uid]["step"]
    text = (update.message.text or "").strip()
    if step == "upi":
        pending[uid]["upi"] = text
        pending[uid]["step"] = "holder"
        await update.message.reply_text(style("Enter the account holder name."))
    elif step == "holder":
        pending[uid]["holder"] = text
        pending[uid]["step"] = "keyword"
        await update.message.reply_text(style("Send your keyword (without /)") + "\nexample: titanxpay")
    elif step == "keyword":
        kw = text.lstrip("/").lower().strip()
        if not kw.isalnum():
            await update.message.reply_text(style("Keyword must be letters/numbers only. Try again."))
            return
        data["keywords"][kw] = {"upi": pending[uid]["upi"], "holder": pending[uid]["holder"]}
        save_data(data)
        del pending[uid]
        await update.message.reply_text(style(f"Keyword /{kw} set successfully. Use /{kw} <amount> anywhere."))
    elif step == "admin_id":
        if not text.isdigit():
            await update.message.reply_text(style("Invalid ID. Send a numeric Telegram user ID."))
            return
        new_admin = int(text)
        if new_admin not in data["admins"]:
            data["admins"].append(new_admin)
            save_data(data)
        del pending[uid]
        await update.message.reply_text(style(f"User {new_admin} is now an admin and can generate payment details."))

async def dynamic_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (update.message.text or "").strip()
    if not text.startswith("/"):
        return
    parts = text[1:].split()
    if not parts:
        return
    kw = parts[0].split("@")[0].lower()
    if kw not in data["keywords"]:
        return
    uid = update.effective_user.id
    if not is_admin(uid):
        await update.message.reply_text(style("Only the owner or admins can generate payment details."))
        return
    info = data["keywords"][kw]
    amount = None
    if len(parts) > 1:
        try:
            amount = float(parts[1].replace(",", ""))
            if amount <= 0: raise ValueError
        except ValueError:
            await update.message.reply_text(style("Invalid amount. Example: /") + kw + " 99")
            return

    b = Builder()
    start = b.offset
    b.add(EMOJI["premium"], "premium").add(style("RIZZ ESCROW PAYMENT"))
    b.quote(start)
    if amount is not None:
        start = b.offset
        b.add(EMOJI["deal"], "deal").add(f"{style('Amount')}: \u20b9{style(fmt(amount))}")
        b.quote(start)
    start = b.offset
    b.add(EMOJI["user"], "user").add(f"{style('Holder Name')}: {style(info['holder'])}")
    b.quote(start)
    start = b.offset
    b.add(EMOJI["id"], "id").add(f"{style('UPI ID')}: {style(info['upi'])}")
    b.quote(start)
    start = b.offset
    b.add(EMOJI["transaction"], "transaction").add(style("After pay send screenshot"))
    b.quote(start)
    start = b.offset
    b.add(EMOJI["warning"], "warning").add(style("Don't pay anyone in DM, they are trying to scam you"))
    b.quote(start)
    start = b.offset
    b.add(EMOJI["error"], "error").add(style("Be careful guys"))
    b.quote(start)
    await update.message.reply_text(b.text, entities=b.entities)

# ================== FLASK SERVER ==================
web = Flask(__name__)
@web.get("/health")
def health():
    return {"status": "ok"}

@web.post("/stop")
def stop_bot():
    token = request.headers.get("X-Stop-Key") or request.args.get("key")
    if token != STOP_SECRET:
        return {"status": "error", "message": "unauthorized"}, 401
    def shutdown():
        time.sleep(1)
        os.kill(os.getpid(), signal.SIGINT)
    threading.Thread(target=shutdown, daemon=True).start()
    return {"status": "stopping"}

def run_flask():
    web.run(host="0.0.0.0", port=PORT)

# ================== MAIN ==================
app = ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("start", start_cmd))
app.add_handler(CommandHandler("owner", owner_cmd))
app.add_handler(CommandHandler("fee", fee_cmd))
app.add_handler(CallbackQueryHandler(panel_cb, pattern="^panel_|^del_"))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, owner_text))
app.add_handler(MessageHandler(filters.COMMAND, dynamic_cmd), group=1)

threading.Thread(target=run_flask, daemon=True).start()
app.run_polling(drop_pending_updates=True, close_loop=False)
