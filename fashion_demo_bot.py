       import os
import logging
import sqlite3
import threading

from http.server import HTTPServer, BaseHTTPRequestHandler
from datetime import datetime

from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
)

from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    ContextTypes,
    ConversationHandler,
    CallbackQueryHandler,
    filters,
)


# ==========================================================
# LOGGING
# ==========================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


# ==========================================================
# CONFIGURATION
# ==========================================================

BOT_TOKEN = os.environ.get("BOT_TOKEN")

# Render Environment Variable မှာ ADMIN_CHAT_ID ထည့်နိုင်ပါတယ်
ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "8582190375")


# ==========================================================
# VALIDATE CONFIGURATION
# ==========================================================

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN environment variable မတွေ့ပါ။ "
        "Render Environment Variables ထဲမှာ BOT_TOKEN ထည့်ပါ။"
    )


# ==========================================================
# RENDER / UPTIMEROBOT WEB SERVER
# ==========================================================

class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):

    def send_ok_response(self, body=b"MM Fashion Demo Bot is running successfully!"):
        self.send_response(200)
        self.send_header(
            "Content-Type",
            "text/plain; charset=utf-8"
        )
        self.send_header(
            "Cache-Control",
            "no-cache"
        )
        self.send_header(
            "Content-Length",
            str(len(body))
        )
        self.end_headers()

        if self.command != "HEAD":
            self.wfile.write(body)

    # ------------------------------------------------------
    # GET
    # ------------------------------------------------------

    def do_GET(self):
        self.send_ok_response()

    # ------------------------------------------------------
    # HEAD
    # ------------------------------------------------------

    def do_HEAD(self):
        self.send_ok_response()

    # ------------------------------------------------------
    # POST
    # ------------------------------------------------------

    def do_POST(self):
        self.send_ok_response(b"OK")

    # ------------------------------------------------------
    # OPTIONS
    # ------------------------------------------------------

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header(
            "Allow",
            "GET, HEAD, POST, OPTIONS"
        )
        self.send_header(
            "Content-Length",
            "0"
        )
        self.end_headers()

    # ------------------------------------------------------
    # Other methods
    # ------------------------------------------------------

    def do_PUT(self):
        self.send_ok_response(b"OK")

    def do_DELETE(self):
        self.send_ok_response(b"OK")

    # ------------------------------------------------------
    # Disable HTTP logs
    # ------------------------------------------------------

    def log_message(self, format, *args):
        return


def run_server():
    port = int(os.environ.get("PORT", "10000"))

    server = HTTPServer(
        ("0.0.0.0", port),
        SimpleHTTPRequestHandler
    )

    logger.info(
        f"Web server running on 0.0.0.0:{port}"
    )

    server.serve_forever()


# Start Web Server
threading.Thread(
    target=run_server,
    daemon=True
).start()


# ==========================================================
# DATABASE
# ==========================================================

DB_NAME = "fashion_store.db"


def get_db():
    return sqlite3.connect(
        DB_NAME,
        timeout=30,
        check_same_thread=False
    )


def init_db():

    conn = get_db()
    cursor = conn.cursor()

    # ------------------------------------------------------
    # Products
    # ------------------------------------------------------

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

    # ------------------------------------------------------
    # Cart
    # ------------------------------------------------------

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

    # ------------------------------------------------------
    # Orders
    # ------------------------------------------------------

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

    # ------------------------------------------------------
    # Sample Products
    # ------------------------------------------------------

    cursor.execute(
        "SELECT COUNT(*) FROM products"
    )

    product_count = cursor.fetchone()[0]

    if product_count == 0:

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
                "မိုးရာသီနှင့် ဆောင်းရာသီတို့အတွက် သင့်လျော်သော ဂျင်းလက်ရှည်အင်္ကျီ။"
            ),

            (
                "🧢 Streetwear Snapback Cap",
                "ဦးထုပ် (Caps)",
                15000,
                "နေပူထဲသွားရန်နှင့် Fashion အတွက် သင့်တော်သော ဦးထုပ်။"
            ),

            (
                "👟 Sport Running Shoes",
                "ဖိနပ် (Shoes)",
                45000,
                "ပေါ့ပါးပြီး အပြေးလေ့ကျင့်ခန်းနှင့် ခရီးသွားရန် သင့်တော်သောဖိနပ်။"
            ),

            (
                "☂️ UV Protection Umbrella",
                "ထီး (Umbrellas)",
                12000,
                "နေရောင်ခြည်ဒဏ်နှင့် မိုးဒဏ်ကို ကာကွယ်ပေးနိုင်သော အရည်အသွေးမြင့်ထီး။"
            ),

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
# PRODUCT IMAGES
# ==========================================================

PRODUCT_IMAGES = {

    "👕 Premium Oversize T-Shirt":
        "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=800",

    "🧥 Classic Denim Jacket":
        "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=800",

    "🧢 Streetwear Snapback Cap":
        "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=800",

    "👟 Sport Running Shoes":
        "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=800",

    "☂️ UV Protection Umbrella":
        "https://images.unsplash.com/photo-1534447677768-be436bb09401?w=800",

}


DEFAULT_PRODUCT_IMAGE = (
    "https://images.unsplash.com/"
    "photo-1441986300917-64674bd600d8?w=800"
)


# ==========================================================
# CONVERSATION STATES
# ==========================================================

NAME, PHONE, ADDRESS = range(3)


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
        ],

    ]

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True
    )


# ==========================================================
# START
# ==========================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):

    text = (
        "🌟 *MM Fashion Store Demo Bot မှ ကြိုဆိုပါတယ်* 🌟\n\n"

        "ဤ Bot သည် Online Shop များအတွက် "
        "အသင့်အသုံးပြုနိုင်သော E-Commerce Telegram Bot Demo ဖြစ်ပါသည်။\n\n"

        "👕 အင်္ကျီ\n"
        "👟 ဖိနပ်\n"
        "🧢 ဦးထုပ်\n"
        "☂️ ထီး\n\n"

        "ပစ္စည်းများကို ပုံနှင့်တကွ ကြည့်ရှုနိုင်ပြီး "
        "Cart ထဲထည့်ကာ Order တင်နိုင်ပါတယ်။\n\n"

        "👇 အောက်ပါ Menu မှ စတင်အသုံးပြုပါ။"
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
        """
        SELECT DISTINCT category
        FROM products
        ORDER BY id
        """
    )

    categories = cursor.fetchall()

    conn.close()

    if not categories:

        await update.message.reply_text(
            "❌ လောလောဆယ် ပစ္စည်းအမျိုးအစား မရှိသေးပါ။"
        )

        return

    keyboard = []

    for category in categories:

        keyboard.append(
            [
                InlineKeyboardButton(
                    category[0],
                    callback_data=f"cat_{category[0]}"
                )
            ]
        )

    await update.message.reply_text(
        "📂 *ကျေးဇူးပြု၍ ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ* 👇",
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
        ORDER BY id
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
                    f"{product[1]} - {product[2]:,} MMK",
                    callback_data=f"prod_{product[0]}"
                )
            ]
        )

    keyboard.append(
        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားများ",
                callback_data="back_to_cats"
            )
        ]
    )

    await query.edit_message_text(
        f"🏷️ *{category}*\n\n"
        "ကြည့်လိုသောပစ္စည်းကို ရွေးချယ်ပါ 👇",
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

    # ------------------------------------------------------
    # Back to categories
    # ------------------------------------------------------

    if query.data == "back_to_cats":

        conn = get_db()
        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT DISTINCT category
            FROM products
            ORDER BY id
            """
        )

        categories = cursor.fetchall()

        conn.close()

        keyboard = [
            [
                InlineKeyboardButton(
                    category[0],
                    callback_data=f"cat_{category[0]}"
                )
            ]
            for category in categories
        ]

        try:
            await query.edit_message_text(
                "📂 *ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ* 👇",
                reply_markup=InlineKeyboardMarkup(keyboard),
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(e)

        return

    # ------------------------------------------------------
    # Product
    # ------------------------------------------------------

    try:
        product_id = int(
            query.data.replace("prod_", "", 1)
        )
    except ValueError:
        return

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT id, name, price, description
        FROM products
        WHERE id = ?
        """,
        (product_id,)
    )

    product = cursor.fetchone()

    conn.close()

    if not product:

        await query.message.reply_text(
            "❌ ပစ္စည်းကို ရှာမတွေ့ပါ။"
        )

        return

    product_name = product[1]
    price = product[2]
    description = product[3]

    photo_url = PRODUCT_IMAGES.get(
        product_name,
        DEFAULT_PRODUCT_IMAGE
    )

    caption = (
        f"✨ *{product_name}*\n\n"

        f"💰 ဈေးနှုန်း: `{price:,}` MMK\n\n"

        f"📝 အသေးစိတ်:\n"
        f"{description}\n\n"

        "ဝယ်ယူလိုပါက အောက်ပါခလုတ်ကို နှိပ်ပါ 👇"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛒 ခြင်းတောင်းထဲသို့ ထည့်မည်",
                callback_data=f"add_{product_id}"
            )
        ],

        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားသို့ ပြန်ရန်",
                callback_data="back_to_cats"
            )
        ],

    ]

    try:
        await query.message.delete()
    except Exception:
        pass

    try:

        await context.bot.send_photo(
            chat_id=query.from_user.id,
            photo=photo_url,
            caption=caption,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown"
        )

    except Exception as e:

        logger.error(
            f"Photo sending failed: {e}"
        )

        await context.bot.send_message(
            chat_id=query.from_user.id,
            text=caption,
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

    user_id = query.from_user.id

    try:

        product_id = int(
            query.data.replace("add_", "", 1)
        )

    except ValueError:

        await query.answer(
            "❌ Product ID မမှန်ပါ။",
            show_alert=True
        )

        return

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT quantity
        FROM cart
        WHERE user_id = ?
        AND product_id = ?
        """,
        (user_id, product_id)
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
            (user_id, product_id)
        )

    else:

        cursor.execute(
            """
            INSERT INTO cart
            (user_id, product_id, quantity)
            VALUES (?, ?, 1)
            """,
            (user_id, product_id)
        )

    conn.commit()
    conn.close()

    await query.answer(
        "✅ ခြင်းတောင်းထဲသို့ ထည့်ပြီးပါပြီ!",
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
        ORDER BY p.id
        """,
        (user_id,)
    )

    items = cursor.fetchall()

    conn.close()

    if not items:

        await update.message.reply_text(
            "🛒 သင့်ခြင်းတောင်းထဲတွင် "
            "ပစ္စည်းမရှိသေးပါ။"
        )

        return

    text = "🛒 *သင့်ခြင်းတောင်းထဲရှိ ပစ္စည်းများ*\n\n"

    total = 0

    for index, item in enumerate(items, 1):

        name = item[0]
        price = item[1]
        quantity = item[2]

        subtotal = price * quantity

        total += subtotal

        text += (
            f"{index}. {name}\n"
            f"   {price:,} MMK × {quantity} "
            f"= `{subtotal:,}` MMK\n\n"
        )

    text += (
        "━━━━━━━━━━━━━━\n"
        f"💵 *စုစုပေါင်း:* `{total:,}` MMK"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛍️ Checkout",
                callback_data="checkout"
            )
        ],

        [
            InlineKeyboardButton(
                "🗑️ ခြင်းတောင်းရှင်းမည်",
                callback_data="clear_cart"
            )
        ],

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
            "🗑️ *ခြင်းတောင်းကို ရှင်းလင်းပြီးပါပြီ။*",
            parse_mode="Markdown"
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

    user_id = query.from_user.id

    # Check cart before starting checkout

    conn = get_db()
    cursor = conn.cursor()

    cursor.execute(
        """
        SELECT COUNT(*)
        FROM cart
        WHERE user_id = ?
        """,
        (user_id,)
    )

    count = cursor.fetchone()[0]

    conn.close()

    if count == 0:

        await query.message.reply_text(
            "❌ သင့်ခြင်းတောင်းထဲမှာ ပစ္စည်းမရှိပါ။"
        )

        return ConversationHandler.END

    await query.message.reply_text(
        "👤 *ကျေးဇူးပြု၍ သင့်နာမည်အပြည့်အစုံကို ရေးပေးပါ။*",
        parse_mode="Markdown"
    )

    return NAME


# ==========================================================
# GET NAME
# ==========================================================

async def get_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    name = update.message.text.strip()

    if not name:

        await update.message.reply_text(
            "❌ နာမည်ထည့်ပေးပါ။"
        )

        return NAME

    context.user_data["customer_name"] = name

    await update.message.reply_text(
        "📱 *ဆက်သွယ်ရန် ဖုန်းနံပါတ်ကို ရေးပေးပါ။*",
        parse_mode="Markdown"
    )

    return PHONE


# ==========================================================
# GET PHONE
# ==========================================================

async def get_phone(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    phone = update.message.text.strip()

    if not phone:

        await update.message.reply_text(
            "❌ ဖုန်းနံပါတ်ထည့်ပေးပါ။"
        )

        return PHONE

    context.user_data["phone"] = phone

    await update.message.reply_text(
        "🏠 *ပစ္စည်းပို့ပေးရမည့် လိပ်စာအပြည့်အစုံကို ရေးပေးပါ။*",
        parse_mode="Markdown"
    )

    return ADDRESS


# ==========================================================
# GET ADDRESS / CREATE ORDER
# ==========================================================

async def get_address(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    user_id = update.message.from_user.id

    address = update.message.text.strip()

    if not address:

        await update.message.reply_text(
            "❌ လိပ်စာထည့်ပေးပါ။"
        )

        return ADDRESS

    context.user_data["address"] = address

    conn = get_db()
    cursor = conn.cursor()

    # ------------------------------------------------------
    # Get Cart
    # ------------------------------------------------------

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

    # ------------------------------------------------------
    # Total
    # ------------------------------------------------------

    total_price = sum(
        item[1] * item[2]
        for item in items
    )

    # ------------------------------------------------------
    # Unique Order ID
    # ------------------------------------------------------

    order_id = (
        f"MFS-"
        f"{datetime.now().strftime('%Y%m%d%H%M%S')}-"
        f"{user_id}"
    )

    current_date = datetime.now().strftime(
        "%Y-%m-%d %H:%M:%S"
    )

    # ------------------------------------------------------
    # Save Order
    # ------------------------------------------------------

    cursor.execute(
        """
        INSERT INTO orders (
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
            current_date,
        )
    )

    # ------------------------------------------------------
    # Clear Cart
    # ------------------------------------------------------

    cursor.execute(
        """
        DELETE FROM cart
        WHERE user_id = ?
        """,
        (user_id,)
    )

    conn.commit()
    conn.close()

    # ------------------------------------------------------
    # Customer Message
    # ------------------------------------------------------

    await update.message.reply_text(

        f"✅ *Order တင်ခြင်း အောင်မြင်ပါပြီ!*\n\n"

        f"📌 Order ID: `{order_id}`\n"
        f"💵 စုစုပေါင်း: `{total_price:,}` MMK\n"
        f"📦 Status: *Pending 🟡*\n\n"

        "Admin မှ Order ကို စစ်ဆေးပြီး "
        "ပစ္စည်းပို့ဆောင်ပေးပါမည်။\n\n"
        "ကျေးဇူးတင်ပါသည် ❤️",

        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )

    # ------------------------------------------------------
    # Admin Notification
    # ------------------------------------------------------

    admin_text = (

        "🚨 *NEW FASHION STORE ORDER*\n\n"

        f"📌 Order ID: `{order_id}`\n"

        f"👤 နာမည်: "
        f"{context.user_data['customer_name']}\n"

        f"📱 ဖုန်း: "
        f"{context.user_data['phone']}\n"

        f"🏠 လိပ်စာ: "
        f"{context.user_data['address']}\n"

        f"💵 ကျသင့်ငွေ: "
        f"`{total_price:,}` MMK\n\n"

        "📦 Status: *Pending 🟡*"
    )

    try:

        await context.bot.send_message(
            chat_id=int(ADMIN_CHAT_ID),
            text=admin_text,
            parse_mode="Markdown"
        )

    except Exception as e:

        logger.error(
            f"Admin notification failed: {e}"
        )

    # Clean user data

    context.user_data.pop(
        "customer_name",
        None
    )

    context.user_data.pop(
        "phone",
        None
    )

    context.user_data.pop(
        "address",
        None
    )

    return ConversationHandler.END


# ==========================================================
# CANCEL CHECKOUT
# ==========================================================

async def cancel_checkout(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    context.user_data.clear()

    await update.message.reply_text(
        "❌ Checkout ကို ပယ်ဖျက်လိုက်ပါပြီ။",
        reply_markup=get_main_menu()
    )

    return ConversationHandler.END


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
            "📦 သင့်မှာ Order မရှိသေးပါ။"
        )

        return

    text = "📦 *သင့်ရဲ့ နောက်ဆုံး Order များ*\n\n"

    for order in orders:

        text += (
            f"🆔 Order ID: `{order[0]}`\n"
            f"💵 Total: `{order[1]:,}` MMK\n"
            f"📌 Status: {order[2]}\n"
            f"🕐 Date: {order[3]}\n"
            "━━━━━━━━━━━━━━\n"
        )

    await update.message.reply_text(
        text,
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )


# ==========================================================
# SUPPORT / CONTACT
# ==========================================================

async def support_contact(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    keyboard = [

        [
            InlineKeyboardButton(
                "👨‍💻 Developer / Admin ကို ဆက်သွယ်ရန်",
                url="https://t.me/superraizo7"
            )
        ]

    ]

    await update.message.reply_text(

        "📞 *MM Fashion Demo Bot Support*\n\n"

        "Bot တည်ဆောက်ခြင်း၊ Custom Bot "
        "မှာယူခြင်းနှင့် Demo အကြောင်း "
        "မေးမြန်းလိုပါက Developer ကို "
        "တိုက်ရိုက်ဆက်သွယ်နိုင်ပါတယ်။",

        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown"
    )


# ==========================================================
# ERROR HANDLER
# ==========================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE
):

    logger.error(
        "Telegram update error:",
        exc_info=context.error
    )


# ==========================================================
# MAIN
# ==========================================================

def main():

    logger.info(
        "Starting MM Fashion Store Demo Bot..."
    )

    # ------------------------------------------------------
    # Build Application
    # ------------------------------------------------------

    app = (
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
            ],

        },

        fallbacks=[
            CommandHandler(
                "cancel",
                cancel_checkout
            )
        ],

        allow_reentry=True
    )

    # ======================================================
    # COMMANDS
    # ======================================================

    app.add_handler(
        CommandHandler(
            "start",
            start
        )
    )

    app.add_handler(
        CommandHandler(
            "cancel",
            cancel_checkout
        )
    )

    # ======================================================
    # MAIN MENU
    # ======================================================

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^🛍️ ပစ္စည်းများကြည့်ရန်$"
            ),
            show_categories
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^🛒 My Cart \(ခြင်းတောင်း\)$"
            ),
            view_cart
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^📦 Order Status စစ်ဆေးရန်$"
            ),
            order_status
        )
    )

    app.add_handler(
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

    app.add_handler(
        CallbackQueryHandler(
            category_callback,
            pattern=r"^cat_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            product_detail_callback,
            pattern=r"^(prod_|back_to_cats)"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            add_to_cart_callback,
            pattern=r"^add_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            cart_actions_callback,
            pattern=r"^(clear_cart)$"
        )
    )

    # Checkout Handler
    # ConversationHandler ကို callback handlers နောက်ပိုင်းမှာ
    # register လုပ်ထားပါတယ်

    app.add_handler(
        checkout_handler
    )

    # ======================================================
    # ERROR HANDLER
    # ======================================================

    app.add_error_handler(
        error_handler
    )

    # ======================================================
    # START POLLING
    # ======================================================

    logger.info(
        "MM Fashion Store Demo Bot started successfully!"
    )

    app.run_polling(
        drop_pending_updates=True
    )


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":
    main()    
