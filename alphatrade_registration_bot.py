
import os
import re
import io
import csv
import sqlite3
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardRemove,
    BotCommand
)
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ConversationHandler,
    ContextTypes,
    filters
)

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
OTHER = "🌍 Boshqa viloyat"

DISTRICTS = [
    "Angor",
    "Bandixon",
    "Boysun",
    "Denov",
    "Jarqo‘rg‘on",
    "Qiziriq",
    "Qumqo‘rg‘on",
    "Muzrabot",
    "Oltinsoy",
    "Sariosiyo",
    "Termiz tumani",
    "Uzun",
    "Sherobod",
    "Sho‘rchi",
    "Termiz shahri",
    OTHER
]


# DATABASE
def init_db():
    with sqlite3.connect(DB) as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                phone TEXT
            )
        """)

        columns = {
            row[1] for row in db.execute("PRAGMA table_info(users)")
        }

        for column in ("trading", "source", "district", "event"):
            if column not in columns:
                db.execute(
                    f"ALTER TABLE users ADD COLUMN {column} TEXT"
                )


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


# RENDER HEALTH CHECK
class HealthHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write(b"AlphaTrade Seminar bot is running")

    def log_message(self, *args):
        pass


def run_health_server():
    port = int(os.getenv("PORT", "10000"))
    server = ThreadingHTTPServer(
        ("0.0.0.0", port),
        HealthHandler
    )
    server.serve_forever()


# BOT COMMANDS
async def set_commands(app):
    await app.bot.set_my_commands([
        BotCommand("start", "Botni boshlash"),
        BotCommand("register", "Ro‘yxatdan o‘tish"),
        BotCommand("admin", "Admin panel"),
        BotCommand("count", "Qatnashchilar soni"),
        BotCommand("list", "Qatnashchilar ro‘yxati"),
        BotCommand("export", "CSV fayl olish")
    ])


# START
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.clear()

    await update.message.reply_text(
        f"Assalomu alaykum! 👋\n\n"
        f"📈 {TITLE}\n"
        "🤝 AlphaTrade Academy × NEXUS TRADING CAPITAL\n"
        "🎓 Bepul oflayn seminar\n"
        f"📅 {DATE}\n"
        f"📍 {PLACE}\n\n"
        "Seminarda prop kompaniyalar bilan ishlash, "
        "prop hisob qoidalari, risk boshqaruvi va "
        "tizimli savdo haqida ma’lumot beriladi.\n\n"
        "Ro‘yxatdan o‘tish uchun pastdagi tugmani bosing.",
        reply_markup=ReplyKeyboardMarkup(
            [[REGISTER]],
            resize_keyboard=True
        )
    )


# REGISTRATION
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
        await update.message.reply_text(
            "Iltimos, ism-familiyangizni to‘liqroq yozing."
        )
        return NAME

    context.user_data["name"] = name

    keyboard = [
        [KeyboardButton(CONTACT, request_contact=True)],
        [MANUAL]
    ]

    await update.message.reply_text(
        "📱 Telefon raqamingizni yuboring yoki qo‘lda yozish tugmasini bosing:",
        reply_markup=ReplyKeyboardMarkup(
            keyboard,
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )

    return PHONE


# PHONE VALIDATION
def clean_phone(raw):
    value = re.sub(r"[\s()\-]", "", raw)

    if value.startswith("00"):
        value = "+" + value[2:]

    digits = re.sub(r"\D", "", value)

    if value.startswith("+") and 10 <= len(digits) <= 15:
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
        contact = update.message.contact
        user = update.effective_user

        if contact.user_id and user and contact.user_id != user.id:
            await update.message.reply_text(
                "Iltimos, o‘zingizning telefon raqamingizni yuboring."
            )
            return PHONE

        phone = clean_phone(contact.phone_number)

    else:
        raw = (update.message.text or "").strip()

        if raw == MANUAL:
            await update.message.reply_text(
                "Telefon raqamingizni yozing.\n"
                "Masalan: +998901234567 yoki 901234567"
            )
            return PHONE

        phone = clean_phone(raw)

    if not phone:
        await update.message.reply_text(
            "Telefon raqami noto‘g‘ri.\n"
            "Qayta yuboring: +998901234567 yoki 901234567"
        )
        return PHONE

    context.user_data["phone"] = phone

    await update.message.reply_text(
        "📍 Qaysi tuman yoki shahardansiz?",
        reply_markup=ReplyKeyboardMarkup(
            [[district] for district in DISTRICTS],
            resize_keyboard=True,
            one_time_keyboard=True
        )
    )

    return DISTRICT


# DISTRICT
async def get_district(update: Update, context: ContextTypes.DEFAULT_TYPE):
    district = (update.message.text or "").strip()

    if district not in DISTRICTS:
        await update.message.reply_text(
            "Iltimos, ro‘yxatdan hududingizni tanlang."
        )
        return DISTRICT

    context.user_data["district"] = district

    await update.message.reply_text(
        "📈 Treyding haqida tushunchangiz bormi?",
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


# TRADING KNOWLEDGE
async def get_trading(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = (update.message.text or "").strip()

    choices = {
        "✅ Ha, tushuncham bor": "Tushuncham bor",
        "🆕 Yo‘q, yangi boshlovchiman": "Yangi boshlovchi"
    }

    if answer not in choices:
        await update.message.reply_text(
            "Iltimos, pastdagi tugmalardan birini tanlang."
        )
        return TRADING

    context.user_data["trading"] = choices[answer]

    await update.message.reply_text(
        "📣 Seminar haqida qayerdan bildingiz?",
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


# SOURCE AND SAVE
async def get_source(update: Update, context: ContextTypes.DEFAULT_TYPE):
    source = (update.message.text or "").strip()

    allowed = [
        "✈️ Telegram",
        "📸 Instagram",
        "▶️ YouTube",
        "👥 Do‘st yoki tanish",
        "📢 Reklama",
        "🔎 Boshqa"
    ]

    if source not in allowed:
        await update.message.reply_text(
            "Iltimos, pastdagi variantlardan birini tanlang."
        )
        return SOURCE

    context.user_data["source"] = source

    save_user(context.user_data)
    context.user_data.clear()

    await update.message.reply_text(
        "🎉 Siz muvaffaqiyatli ro‘yxatdan o‘tdingiz!\n\n"
        f"📅 {DATE}\n"
        f"📍 {PLACE}\n"
        "🤝 AlphaTrade Academy × NEXUS TRADING CAPITAL\n\n"
        "Seminar yangiliklari uchun kanalimizga qo‘shiling:\n"
        f"{CHANNEL}",
        reply_markup=ReplyKeyboardRemove()
    )

    return ConversationHandler.END


# ADMIN
def is_admin(update):
    return bool(
        update.effective_user
        and update.effective_user.id == ADMIN_ID
    )


async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text(
            "Bu buyruq faqat admin uchun."
        )
        return

    await update.message.reply_text(
        "🔐 ADMIN PANEL\n\n"
        "/count — qatnashchilar soni\n"
        "/list — qatnashchilar ro‘yxati\n"
        "/export — CSV fayl olish"
    )


async def count_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text(
            "Bu buyruq faqat admin uchun."
        )
        return

    with sqlite3.connect(DB) as db:
        total = db.execute(
            "SELECT COUNT(*) FROM users WHERE event = ?",
            (EVENT,)
        ).fetchone()[0]

    await update.message.reply_text(
        f"👥 Yangi seminar uchun ro‘yxatdan o‘tganlar: {total} ta"
    )


async def list_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text(
            "Bu buyruq faqat admin uchun."
        )
        return

    with sqlite3.connect(DB) as db:
        rows = db.execute("""
            SELECT id, name, phone, district, trading, source
            FROM users
            WHERE event = ?
            ORDER BY id DESC
            LIMIT 100
        """, (EVENT,)).fetchall()

    if not rows:
        await update.message.reply_text(
            "Hozircha yangi seminar qatnashchilari yo‘q."
        )
        return

    for i in range(0, len(rows), 5):
        message = "📋 SEMINAR QATNASHCHILARI\n\n"

        for row in rows[i:i + 5]:
            message += (
                f"#{row[0]}\n"
                f"👤 {row[1] or '—'}\n"
                f"📞 {row[2] or '—'}\n"
                f"📍 Hudud: {row[3] or '—'}\n"
                f"📈 Treyding: {row[4] or '—'}\n"
                f"📣 Manba: {row[5] or '—'}\n\n"
            )

        await update.message.reply_text(message)


async def export_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        await update.message.reply_text(
            "Bu buyruq faqat admin uchun."
        )
        return

    with sqlite3.connect(DB) as db:
        rows = db.execute("""
            SELECT id, name, phone, district, trading, source
            FROM users
            WHERE event = ?
            ORDER BY id
        """, (EVENT,)).fetchall()

    if not rows:
        await update.message.reply_text(
            "Eksport uchun yangi seminar ma’lumoti yo‘q."
        )
        return

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "ID",
        "Ism-familiya",
        "Telefon",
        "Tuman/viloyat",
        "Treyding bilimi",
        "Manba"
    ])

    writer.writerows(rows)

    file_data = io.BytesIO(
        output.getvalue().encode("utf-8-sig")
    )
    file_data.name = "17-yanvar-seminar-qatnashchilari.csv"

    await update.message.reply_document(
        document=file_data,
        filename=file_data.name,
        caption="📥 17-yanvar seminar qatnashchilari"
    )


# ERROR HANDLER
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    print(f"Bot xatosi: {context.error}")


# MAIN
def main():
    if not TOKEN:
        raise RuntimeError(
            "TELEGRAM_BOT_TOKEN Render Environment Variables da topilmadi."
        )

    init_db()

    threading.Thread(
        target=run_health_server,
        daemon=True
    ).start()

    app = (
        Application.builder()
        .token(TOKEN)
        .post_init(set_commands)
        .build()
    )

    conversation = ConversationHandler(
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

    app.add_handler(conversation)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CommandHandler("count", count_users))
    app.add_handler(CommandHandler("list", list_users))
    app.add_handler(CommandHandler("export", export_users))

    app.add_error_handler(error_handler)

    print("AlphaTrade Seminar bot ishga tushdi.")

    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
