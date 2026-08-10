import os
import logging
import sqlite3
import threading
import time

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from datetime import datetime

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
    filters
)


# ==========================================================
# LOGGING
# ==========================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


# ==========================================================
# KEEP ALIVE / HEALTH SERVER
# Render Web Service + UptimeRobot
# ==========================================================

class HealthCheckHandler(BaseHTTPRequestHandler):

    def _send_response(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()

    # UptimeRobot / HTTP HEAD request
    def do_HEAD(self):
        self._send_response()

    # Normal browser / UptimeRobot GET request
    def do_GET(self):

        # Health check endpoint
        if self.path == "/health":
            self._send_response()
            self.wfile.write(
                b"MM Fashion Demo Bot is ONLINE"
            )
            return

        # Root endpoint
        self._send_response()
        self.wfile.write(
            b"MM Fashion Demo Bot is Active!"
        )

    # Prevent 501 for unsupported methods
    def do_POST(self):
        self.send_response(405)
        self.send_header("Content-Type", "text/plain")
        self.end_headers()
        self.wfile.write(b"Method Not Allowed")

    def log_message(self, format, *args):
        return


def run_health_server():

    port = int(os.environ.get("PORT", "8080"))

    try:
        server = ThreadingHTTPServer(
            ("0.0.0.0", port),
            HealthCheckHandler
        )

        logger.info(
            f"Health server started successfully on port {port}"
        )

        server.serve_forever()

    except Exception as e:
        logger.exception(
            f"Health server failed: {e}"
        )


# Start web server
health_thread = threading.Thread(
    target=run_health_server,
    daemon=True
)

health_thread.start()


# ==========================================================
# CONFIGURATION
# ==========================================================

BOT_TOKEN = os.environ.get("BOT_TOKEN")

ADMIN_CHAT_ID = int(
    os.environ.get(
        "ADMIN_CHAT_ID",
        "8582190375"
    )
)


# ==========================================================
# CHECK BOT TOKEN
# ==========================================================

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN environment variable is missing!"
    )


# ==========================================================
# CONVERSATION STATES
# ==========================================================

NAME, PHONE, ADDRESS = range(3)


# ==========================================================
# PRODUCT IMAGES
# ==========================================================

PRODUCT_IMAGES = {

    "👕 Premium Oversize T-Shirt":
        "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=500",

    "🧥 Classic Denim Jacket":
        "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=500",

    "🧢 Streetwear Snapback Cap":
        "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=500",

    "👟 Sport Running Shoes":
        "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500",

    "☂️ UV Protection Umbrella":
        "https://images.unsplash.com/photo-1534447677768-be436bb09401?w=500"
}


# ==========================================================
# DATABASE
# ==========================================================

DB_NAME = "fashion_store.db"


def get_db():

    return sqlite3.connect(
        DB_NAME,
        timeout=30
    )


def init_db():

    conn = get_db()
    cursor = conn.cursor()

    # Products
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price INTEGER NOT NULL,
            description TEXT
        )
        """
    )

    # Cart
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS cart (
            user_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            UNIQUE(user_id, product_id)
        )
        """
    )

    # Orders
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            phone TEXT NOT NULL,
            address TEXT NOT NULL,
            total_price INTEGER NOT NULL,
            status TEXT NOT NULL,
            created_date TEXT NOT NULL
        )
        """
    )

    # Insert demo products only if empty
    cursor.execute(
        "SELECT COUNT(*) FROM products"
    )

    count = cursor.fetchone()[0]

    if count == 0:

        sample_products = [

            (
                "👕 Premium Oversize T-Shirt",
                "အင်္ကျီ (Clothes)",
                25000,
                "အရည်အသွေးကောင်းမွန်သော Cotton အထည်သား၊ ဆန်းသစ်သော Design။"
            ),

            (
                "🧥 Classic Denim Jacket",
                "အင်္ကျီ (Clothes)",
                55000,
                "မိုးရာသီနှင့် ဆောင်းရာသီတို့အတွက် အထူးသင့်လျော်သော ဂျင်းလက်ရှည်အင်္ကျီ။"
            ),

            (
                "🧢 Streetwear Snapback Cap",
                "ဦးထုပ် (Caps)",
                15000,
                "နေပူထဲသွားရန်နှင့် Fashion အတွက် မျက်နှာလိုက်သော ဦးထုပ်။"
            ),

            (
                "👟 Sport Running Shoes",
                "ဖိနပ် (Shoes)",
                45000,
                "ပေါ့ပါးပြီး အပြေးလေ့ကျင့်ခန်းနှင့် ခရီးသွားရန် အကောင်းဆုံးဖိနပ်။"
            ),

            (
                "☂️ UV Protection Umbrella",
                "ထီး (Umbrellas)",
                12000,
                "နေရောင်ခြည်ဒဏ်နှင့် မိုးဒဏ်ကို ကာကွယ်ပေးနိုင်သော အရည်အသွေးမြင့်ထီး။"
            )

        ]

        cursor.executemany(
            """
            INSERT INTO products
            (name, category, price, description)
            VALUES (?, ?, ?, ?)
            """,
            sample_products
        )

    conn.commit()
    conn.close()

    logger.info("Database initialized successfully.")


init_db()


# ==========================================================
# MAIN MENU
# ==========================================================

def get_main_menu():

    keyboard = [

        [
            "🛍️ ပစ္စည်းများကြည့်ရန်",
            "🛒 My Cart (ခြင်းတောင်း)"
        ],

        [
            "📦 Order Status စစ်ဆေးရန်",
            "📞 ဆက်သွယ်ရန် / Admin"
        ]

    ]

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True
    )


# ==========================================================
# START
# ==========================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    text = (
        "🌟 **MM Fashion Store (Demo Bot) မှ ကြိုဆိုပါတယ်** 🌟\n\n"

        "ဤ Bot သည် Online Shop များအတွက် "
        "အသင့်သုံးနိုင်သော E-Commerce Telegram Bot Demo ဖြစ်ပါသည်။\n\n"

        "အောက်ပါ Menu များကို အသုံးပြု၍ "
        "အင်္ကျီ၊ ဖိနပ်၊ ဦးထုပ် နှင့် ထီးများကို "
        "ပုံနှင့်တကွ စမ်းသပ်ဝယ်ယူကြည့်ရှုနိုင်ပါသည် 👇"
    )

    await update.message.reply_text(
        text,
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )


# ==========================================================
# SHOW CATEGORIES
# ==========================================================

async def show_categories(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        "SELECT DISTINCT category FROM products"
    )

    categories = cursor.fetchall()

    conn.close()

    keyboard = []

    for cat in categories:

        keyboard.append(
            [
                InlineKeyboardButton(
                    cat[0],
                    callback_data=f"cat_{cat[0]}"
                )
            ]
        )

    await update.message.reply_text(
        "📂 **ကျေးဇူးပြု၍ လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ -**",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


# ==========================================================
# CATEGORY CALLBACK
# ==========================================================

async def category_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    category = query.data.replace(
        "cat_",
        "",
        1
    )

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, name, price
        FROM products
        WHERE category = ?
        """,
        (category,)
    )

    products = cursor.fetchall()

    conn.close()

    keyboard = []

    for product in products:

        keyboard.append(
            [
                InlineKeyboardButton(
                    f"👁️ {product[1]} - {product[2]:,} MMK",
                    callback_data=f"prod_{product[0]}"
                )
            ]
        )

    keyboard.append(
        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားများသို့ ပြန်သွားရန်",
                callback_data="back_to_cats"
            )
        ]
    )

    await query.edit_message_text(
        f"🏷️ **{category} ထဲမှ ပစ္စည်းများ:**\n\n"
        "ကျေးဇူးပြု၍ ကြည့်လိုသော ပစ္စည်းကို နှိပ်ပါ 👇",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


# ==========================================================
# PRODUCT DETAIL
# ==========================================================

async def product_detail_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    # Back to categories
    if query.data == "back_to_cats":

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "SELECT DISTINCT category FROM products"
        )

        categories = cursor.fetchall()

        conn.close()

        keyboard = [

            [
                InlineKeyboardButton(
                    cat[0],
                    callback_data=f"cat_{cat[0]}"
                )
            ]

            for cat in categories
        ]

        await query.edit_message_text(
            "📂 **ကျေးဇူးပြု၍ လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ -**",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )

        return

    # Product ID
    try:

        prod_id = int(
            query.data.replace(
                "prod_",
                "",
                1
            )
        )

    except ValueError:

        await query.answer(
            "❌ Product မတွေ့ပါ။",
            show_alert=True
        )

        return

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, name, price, description
        FROM products
        WHERE id = ?
        """,
        (prod_id,)
    )

    prod = cursor.fetchone()

    conn.close()

    if not prod:

        await query.answer(
            "❌ Product မတွေ့ပါ။",
            show_alert=True
        )

        return

    product_name = prod[1]

    photo_url = PRODUCT_IMAGES.get(
        product_name,
        "https://images.unsplash.com/photo-1441986300917-64674bd600d8?w=500"
    )

    caption = (

        f"✨ **{product_name}**\n\n"

        f"💰 ဈေးနှုန်း: `{prod[2]:,}` MMK\n"

        f"📝 အသေးစိတ်: {prod[3]}\n\n"

        "ဝယ်ယူလိုပါက အောက်ပါခလုတ်ကို နှိပ်ပါ 👇"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛒 ခြင်းတောင်းထဲသို့ ထည့်မည်",
                callback_data=f"add_{prod[0]}"
            )
        ],

        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားသို့ ပြန်ရန်",
                callback_data="back_to_cats"
            )
        ]

    ]

    try:

        await query.message.delete()

    except Exception:

        pass

    await context.bot.send_photo(
        chat_id=query.from_user.id,
        photo=photo_url,
        caption=caption,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


# ==========================================================
# ADD TO CART
# ==========================================================

async def add_to_cart_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    prod_id = int(
        query.data.replace(
            "add_",
            "",
            1
        )
    )

    user_id = query.from_user.id

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT quantity
        FROM cart
        WHERE user_id = ?
        AND product_id = ?
        """,
        (user_id, prod_id)
    )

    item = cursor.fetchone()

    if item:

        cursor.execute(
            """
            UPDATE cart
            SET quantity = quantity + 1
            WHERE user_id = ?
            AND product_id = ?
            """,
            (user_id, prod_id)
        )

    else:

        cursor.execute(
            """
            INSERT INTO cart
            (user_id, product_id, quantity)
            VALUES (?, ?, 1)
            """,
            (user_id, prod_id)
        )

    conn.commit()
    conn.close()

    await query.answer(
        "✅ ပစ္စည်းကို ခြင်းတောင်းထဲသို့ ထည့်ပြီးပါပြီ!",
        show_alert=True
    )


# ==========================================================
# VIEW CART
# ==========================================================

async def view_cart(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_id = update.message.from_user.id

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            p.name,
            p.price,
            c.quantity,
            p.id

        FROM cart c

        JOIN products p
        ON c.product_id = p.id

        WHERE c.user_id = ?
        """,
        (user_id,)
    )

    items = cursor.fetchall()

    conn.close()

    if not items:

        await update.message.reply_text(
            "🛒 သင့်ခြင်းတောင်း (Cart) ထဲတွင် "
            "ပစ္စည်းမရှိသေးပါ။"
        )

        return

    text = (
        "🛒 **သင့်ခြင်းတောင်းထဲရှိ ပစ္စည်းများ:**\n\n"
    )

    total = 0

    for idx, item in enumerate(items, 1):

        subtotal = item[1] * item[2]

        total += subtotal

        text += (
            f"{idx}. {item[0]} "
            f"x {item[2]} = "
            f"`{subtotal:,}` MMK\n"
        )

    text += (
        "\n--------------------\n"
        f"💵 **စုစုပေါင်း ကျသင့်ငွေ:** "
        f"`{total:,}` MMK"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛍️ ငွေချေမည် (Checkout)",
                callback_data="checkout"
            )
        ],

        [
            InlineKeyboardButton(
                "🗑️ ခြင်းတောင်းရှင်းလင်းမည်",
                callback_data="clear_cart"
            )
        ]

    ]

    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


# ==========================================================
# CART ACTIONS
# ==========================================================

async def cart_actions_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id

    if query.data == "clear_cart":

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            "DELETE FROM cart WHERE user_id = ?",
            (user_id,)
        )

        conn.commit()
        conn.close()

        await query.edit_message_text(
            "🗑️ ခြင်းတောင်းကို ရှင်းလင်းပြီးပါပြီ။"
        )


# ==========================================================
# CHECKOUT START
# ==========================================================

async def checkout_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    query = update.callback_query

    await query.answer()

    await query.message.reply_text(
        "👤 ကျေးဇူးပြု၍ သင့်နာမည် အပြည့်အစုံကို ရေးပေးပါ။"
    )

    return NAME


# ==========================================================
# GET NAME
# ==========================================================

async def get_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data["customer_name"] = (
        update.message.text.strip()
    )

    await update.message.reply_text(
        "📱 ဆက်သွယ်ရန် ဖုန်းနံပါတ်ကို ရေးပေးပါ။"
    )

    return PHONE


# ==========================================================
# GET PHONE
# ==========================================================

async def get_phone(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data["phone"] = (
        update.message.text.strip()
    )

    await update.message.reply_text(
        "🏠 ပစ္စည်းပို့ပေးရမည့် "
        "လိပ်စာအပြည့်အစုံကို ရေးပေးပါ။"
    )

    return ADDRESS


# ==========================================================
# GET ADDRESS + CREATE ORDER
# ==========================================================

async def get_address(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_id = update.message.from_user.id

    context.user_data["address"] = (
        update.message.text.strip()
    )

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            p.name,
            p.price,
            c.quantity

        FROM cart c

        JOIN products p
        ON c.product_id = p.id

        WHERE c.user_id = ?
        """,
        (user_id,)
    )

    items = cursor.fetchall()

    if not items:

        conn.close()

        await update.message.reply_text(
            "❌ ခြင်းတောင်းထဲတွင် ပစ္စည်းမရှိတော့ပါ။"
        )

        return ConversationHandler.END

    total_price = sum(
        item[1] * item[2]
        for item in items
    )

    # More unique Order ID
    order_id = (
        f"MFS-"
        f"{datetime.now().strftime('%Y%m%d%H%M%S')}-"
        f"{user_id % 10000:04d}"
    )

    current_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    cursor.execute(
        """
        INSERT INTO orders
        (
            order_id,
            user_id,
            customer_name,
            phone,
            address,
            total_price,
            status,
            created_date
        )

        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id,
            user_id,
            context.user_data["customer_name"],
            context.user_data["phone"],
            context.user_data["address"],
            total_price,
            "Pending 🟡",
            current_date
        )
    )

    cursor.execute(
        "DELETE FROM cart WHERE user_id = ?",
        (user_id,)
    )

    conn.commit()
    conn.close()

    # Customer message
    await update.message.reply_text(

        f"✅ **Order တင်ခြင်း အောင်မြင်ပါပြီ!**\n\n"

        f"📌 Order ID: `{order_id}`\n"

        f"💵 စုစုပေါင်း: `{total_price:,}` MMK\n\n"

        "Admin မှ Order ကို စစ်ဆေးပြီး "
        "ပစ္စည်းပို့ဆောင်ပေးပါမည်။\n\n"

        "ကျေးဇူးတင်ပါသည် ❤️",

        reply_markup=get_main_menu(),

        parse_mode="Markdown"
    )

    # Admin notification
    admin_text = (

        "🚨 **NEW FASHION STORE ORDER!**\n\n"

        f"📌 Order ID: `{order_id}`\n"

        f"👤 နာမည်: "
        f"{context.user_data['customer_name']}\n"

        f"📱 ဖုန်း: "
        f"{context.user_data['phone']}\n"

        f"🏠 လိပ်စာ: "
        f"{context.user_data['address']}\n"

        f"💵 ကျသင့်ငွေ: "
        f"`{total_price:,}` MMK"
    )

    try:

        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=admin_text,
            parse_mode="Markdown"
        )

    except Exception as e:

        logger.error(
            f"Failed to send admin notification: {e}"
        )

    context.user_data.clear()

    return ConversationHandler.END


# ==========================================================
# SUPPORT
# ==========================================================

async def support_contact(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    keyboard = [

        [
            InlineKeyboardButton(
                "👨‍💻 ဆက်သွယ်ရန် Developer / Admin",
                url="https://t.me/superraizo7"
            )
        ]

    ]

    await update.message.reply_text(

        "📞 ဤ Demo Bot နှင့်ပတ်သက်၍ "
        "မေးမြန်းလိုသည်များကို အောက်ပါခလုတ်မှတစ်ဆင့် "
        "တိုက်ရိုက် ဆက်သွယ်နိုင်ပါသည် -",

        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ==========================================================
# ORDER STATUS
# ==========================================================

async def order_status(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_id = update.message.from_user.id

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT
            order_id,
            total_price,
            status,
            created_date

        FROM orders

        WHERE user_id = ?

        ORDER BY created_date DESC

        LIMIT 5
        """,
        (user_id,)
    )

    orders = cursor.fetchall()

    conn.close()

    if not orders:

        await update.message.reply_text(
            "📦 သင့်မှာ Order မှတ်တမ်း မရှိသေးပါ။"
        )

        return

    text = "📦 **သင့် Order Status များ**\n\n"

    for order in orders:

        text += (
            f"📌 `{order[0]}`\n"
            f"💵 {order[1]:,} MMK\n"
            f"📊 Status: {order[2]}\n"
            f"🕐 {order[3]}\n\n"
        )

    await update.message.reply_text(
        text,
        parse_mode="Markdown"
    )


# ==========================================================
# MAIN
# ==========================================================

def main():

    logger.info(
        "Starting MM Fashion Store Demo Bot..."
    )

    application = (
        Application
        .builder()
        .token(BOT_TOKEN)
        .build()
    )

    # ======================================================
    # CHECKOUT CONVERSATION
    # ======================================================

    checkout_handler = ConversationHandler(

        entry_points=[
            CallbackQueryHandler(
                checkout_start,
                pattern=r"^checkout$"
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
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_phone
                )
            ],

            ADDRESS: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    get_address
                )
            ]

        },

        fallbacks=[],

        allow_reentry=True
    )

    # ======================================================
    # COMMANDS
    # ======================================================

    application.add_handler(
        CommandHandler("start", start)
    )

    # ======================================================
    # MAIN MENU
    # ======================================================

    application.add_handler(
        MessageHandler(
            filters.Regex(
                r"^🛍️ ပစ္စည်းများကြည့်ရန်$"
            ),
            show_categories
        )
    )

    application.add_handler(
        MessageHandler(
            filters.Regex(
                r"^🛒 My Cart \(ခြင်းတောင်း\)$"
            ),
            view_cart
        )
    )

    application.add_handler(
        MessageHandler(
            filters.Regex(
                r"^📦 Order Status စစ်ဆေးရန်$"
            ),
            order_status
        )
    )

    application.add_handler(
        MessageHandler(
            filters.Regex(
                r"^📞 ဆက်သွယ်ရန် / Admin$"
            ),
            support_contact
        )
    )

    # ======================================================
    # CALLBACKS
    # ======================================================

    application.add_handler(
        CallbackQueryHandler(
            category_callback,
            pattern=r"^cat_"
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            product_detail_callback,
            pattern=r"^(prod_|back_to_cats)"
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            add_to_cart_callback,
            pattern=r"^add_"
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            cart_actions_callback,
            pattern=r"^clear_cart$"
        )
    )

    # Checkout must be added
    application.add_handler(
        checkout_handler
    )

    # ======================================================
    # START BOT
    # ======================================================

    logger.info(
        "MM Fashion Store Demo Bot started successfully."
    )

    application.run_polling(
        drop_pending_updates=True
    )


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":
    main()
