
import os
import re
import io
import csv
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove, BotCommand
from telegram.ext import Application, CommandHandler, MessageHandler, ConversationHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
ADMIN_ID = 671517993
DB = "registrations.db"

EVENT = "prop_seminar_2027_01_17"
DATE = "17-yanvar 2027-yil"
PLACE = "Denov shahri"
TITLE = "PROP TRADING: IMKONIYAT VA TIZIMLI DAROMAD"
CHANNEL = "https://t.me/+5fcC7FR4NZBhMWQ6"

NAME, PHONE, DISTRICT, TRADING, SOURCE = range(5)

REGISTER = "📝 Ro‘yxatdan o‘tish"
CONTACT = "📲 Telegram raqamni yuborish"
MANUAL = "✍️ Raqamni qo‘lda yozish"

DISTRICTS = [
    "Angor", "Bandixon", "Boysun", "Denov",
    "Jarqo‘rg‘on", "Qiziriq", "Qumqo‘rg‘on",
    "Muzrabot", "Oltinsoy", "Sariosiyo",
    "Termiz tumani", "Uzun", "Sherobod",
    "Sho‘rchi", "Termiz shahri"
]


def init_db():
    with sqlite3.connect(DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                phone TEXT
            )
        """)

        cols = {r[1] for r in db.execute("PRAGMA table_info(users)")}

        for col in ("trading", "source", "district", "event"):
            if col not in cols:
                db.execute(f"ALTER TABLE users ADD COLUMN {col} TEXT")


def save_user(data):
    with sqlite3.connect(DB) as db:
        db.execute("""
            INSERT INTO users
            (name, phone, district, trading, source, event)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            data["name"],
            data["phone"],
            data["district"],
            data["trading"],
            data["source"],
            EVENT
        ))


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"Bot is running")

    def log_message(self, *args):
        pass


def run_health():
    port = int(os.getenv("PORT", "10000"))
    ThreadingHTTPServer(("0.0.0.0", port), Health).serve_forever()


async def commands(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Botni boshlash"),
        BotCommand("register", "Ro‘yxatdan o‘tish"),
        BotCommand("admin", "Admin panel"),
        BotCommand("count", "Qatnashchilar soni"),
        BotCommand("list", "Qatnashchilar ro‘yxati"),
        BotCommand("export", "CSV olish")
    ])


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        f"Assalomu alaykum! 👋\n\n"
        f"📈 {TITLE}\n"
        "🤝 AlphaTrade Academy × NEXUS TRADING CAPITAL\n"
        "🎓 Bepul oflayn seminar\n"
        f"📅 {DATE}\n"
        f"📍 {PLACE}\n\n"
        "Seminarda prop kompaniyalar, prop hisob qoidalari, "
        "risk boshqaruvi va tizimli savdo haqida ma’lumot beriladi.\n\n"
        "Ro‘yxatdan o‘tish uchun tugmani bosing.",
        reply_markup=ReplyKeyboardMarkup(
            [[REGISTER]],
            resize_keyboard=True
        )
    )


async def register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        "Ism-familiyangizni yozing:",
        reply_markup=ReplyKeyboardRemove()
    )
    return NAME


async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = (update.message.text or "").strip()

    if len(name) < 3:
        await update.message.reply_text("Ism-familiyangizni to‘liqroq yozing.")
        return NAME

    context.user_data["name"] = name

    keys = [
        [KeyboardButton(CONTACT, request_contact=True)],
        [MANUAL]
    ]

    await update.message.reply_text(
        "Telefon raqamingizni yuboring yoki qo‘lda yozish tugmasini bosing:",
        reply_markup=ReplyKeyboardMarkup(
            keys,
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )
    return PHONE


def clean_phone(raw):
    s = re.sub(r"[\s()\-]", "", raw)

    if s.startswith("00"):
        s = "+" + s[2:]

    digits = re.sub(r"\D", "", s)

    if s.startswith("+") and 10 <= len(digits) <= 15:
        return "+" + digits

    if len(digits) == 9:
        return "+998" + digits

    if len(digits) == 12 and digits.startswith("998"):
        return "+" + digits

    if 10 <= len(digits) <= 15:
        return "+" + digits

    return None


async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message.contact:
        c = update.message.contact

        if c.user_id and c.user_id != update.effective_user.id:
            await update.message.reply_text(
                "Iltimos, o‘zingizning raqamingizni yuboring."
            )
            return PHONE

        phone = clean_phone(c.phone_number)

    else:
        raw = (update.message.text or "").strip()

        if raw == MANUAL:
            await update.message.reply_text(
                "Raqamingizni yozing.\n"
                "Masalan: +998901234567 yoki 901234567"
            )
            return PHONE

        phone = clean_phone(raw)

    if not phone:
        await update.message.reply_text(
            "Raqam noto‘g‘ri. Qayta yuboring:\n"
            "+998901234567 yoki 901234567"
        )
        return PHONE

    context.user_data["phone"] = phone

    await update.message.reply_text(
        "Qaysi tuman yoki shahardansiz?",
        reply_markup=ReplyKeyboardMarkup(
            [[d] for d in DISTRICTS],
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )
    return DISTRICT


async def get_district(update: Update, context: ContextTypes.DEFAULT_TYPE):
    d = (update.message.text or "").strip()

    if d not in DISTRICTS:
        await update.message.reply_text(
            "Iltimos, ro‘yxatdan tuman yoki shahringizni tanlang."
        )
        return DISTRICT

    context.user_data["district"] = d

    await update.message.reply_text(
        "Treyding haqida tushunchangiz bormi?",
        reply_markup=ReplyKeyboardMarkup(
            [
                ["✅ Ha, tushuncham bor"],
                ["🆕 Yo‘q, yangi boshlovchiman"]
            ],
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )
    return TRADING


async def get_trading(update: Update, context: ContextTypes.DEFAULT_TYPE):
    a = (update.message.text or "").strip()

    choices = {
        "✅ Ha, tushuncham bor": "Tushuncham bor",
        "🆕 Yo‘q, yangi boshlovchiman": "Yangi boshlovchi"
    }

    if a not in choices:
        await update.message.reply_text("Pastdagi tugmalardan birini tanlang.")
        return TRADING

    context.user_data["trading"] = choices[a]

    await update.message.reply_text(
        "Seminar haqida qayerdan bildingiz?",
        reply_markup=ReplyKeyboardMarkup(
            [
                ["✈️ Telegram", "📸 Instagram"],
                ["▶️ YouTube", "👥 Do‘st yoki tanish"],
                ["📢 Reklama", "🔎 Boshqa"]
            ],
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )
    return SOURCE


async def get_source(update: Update, context: ContextTypes.DEFAULT_TYPE):
    src = (update.message.text or "").strip()

    allowed = [
        "✈️ Telegram",
        "📸 Instagram",
        "▶️ YouTube",
        "👥 Do‘st yoki tanish",
        "📢 Reklama",
        "🔎 Boshqa"
    ]

    if src not in allowed:
        await update.message.reply_text("Pastdagi variantlardan birini tanlang.")
        return SOURCE

    context.user_data["source"] = src

    save_user(context.user_data)
    context.user_data.clear()

    await update.message.reply_text(
        f"Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz! 🎉\n\n"
        f"📅 {DATE}\n"
        f"📍 {PLACE}\n"
        "🤝 AlphaTrade Academy × NEXUS TRADING CAPITAL\n\n"
        "Seminar yangiliklari uchun kanalga qo‘shiling:\n"
        f"{CHANNEL}",
        reply_markup=ReplyKeyboardRemove()
    )

    return ConversationHandler.END


def admin_ok(update):
    return bool(
        update.effective_user
        and update.effective_user.id == ADMIN_ID
    )


async def admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not admin_ok(update):
        await update.message.reply_text("Bu buyruq faqat admin uchun.")
        return

    await update.message.reply_text(
        "🔐 ADMIN PANEL\n"
        "/count — qatnashchilar soni\n"
        "/list — qatnashchilar ro‘yxati\n"
        "/export — CSV fayl"
    )


async def count(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not admin_ok(update):
        await update.message.reply_text("Bu buyruq faqat admin uchun.")
        return

    with sqlite3.connect(DB) as db:
        n = db.execute(
            "SELECT COUNT(*) FROM users WHERE event=?",
            (EVENT,)
        ).fetchone()[0]

    await update.message.reply_text(
        f"Yangi seminar uchun ro‘yxatdan o‘tganlar: {n} ta"
    )


async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not admin_ok(update):
        await update.message.reply_text("Bu buyruq faqat admin uchun.")
        return

    with sqlite3.connect(DB) as db:
        rows = db.execute("""
            SELECT id, name, phone, district, trading, source
            FROM users
            WHERE event=?
            ORDER BY id DESC
            LIMIT 100
        """, (EVENT,)).fetchall()

    if not rows:
        await update.message.reply_text("Hozircha ro‘yxatdan o‘tganlar yo‘q.")
        return

    for i in range(0, len(rows), 5):
        msg = "📋 SEMINAR QATNASHCHILARI\n\n"

        for r in rows[i:i + 5]:
            msg += (
                f"#{r[0]}\n"
                f"👤 {r[1]}\n"
                f"📞 {r[2]}\n"
                f"📍 {r[3]}\n"
                f"📈 {r[4]}\n"
                f"📣 {r[5]}\n\n"
            )

        await update.message.reply_text(msg)


async def export_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not admin_ok(update):
        await update.message.reply_text("Bu buyruq faqat admin uchun.")
        return

    with sqlite3.connect(DB) as db:
        rows = db.execute("""
            SELECT id, name, phone, district, trading, source
            FROM users
            WHERE event=?
            ORDER BY id
        """, (EVENT,)).fetchall()

    if not rows:
        await update.message.reply_text("Eksport uchun ma’lumot yo‘q.")
        return

    out = io.StringIO()
    w = csv.writer(out)

    w.writerow([
        "ID",
        "Ism-familiya",
        "Telefon",
        "Tuman/shahar",
        "Treyding bilimi",
        "Manba"
    ])

    w.writerows(rows)

    f = io.BytesIO(out.getvalue().encode("utf-8-sig"))
    f.name = "17-yanvar-seminar.csv"

    await update.message.reply_document(
        f,
        filename=f.name
    )


async def errors(update, context):
    print("Bot xatosi:", context.error)


def main():
    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN Render Environment Variables da topilmadi"
        )

    init_db()

    threading.Thread(
        target=run_health,
        daemon=True
    ).start()

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(commands)
        .build()
    )

    conv = ConversationHandler(
        entry_points=[
            CommandHandler("register", register),
            MessageHandler(
                filters.Regex(r"^📝 Ro‘yxatdan o‘tish$"),
                register
            )
        ],
        states={
            NAME: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_name
                )
            ],
            PHONE: [
                MessageHandler(filters.CONTACT, get_phone),
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_phone
                )
            ],
            DISTRICT: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_district
                )
            ],
            TRADING: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_trading
                )
            ],
            SOURCE: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_source
                )
            ]
        },
        fallbacks=[],
        allow_reentry=True
    )

    app.add_handler(conv)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin))
    app.add_handler(CommandHandler("count", count))
    app.add_handler(CommandHandler("list", list_users))
    app.add_handler(CommandHandler("export", export_users))

    app.add_error_handler(errors)

    print("AlphaTrade Seminar bot ishga tushdi")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
