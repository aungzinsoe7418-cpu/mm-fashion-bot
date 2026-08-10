import os
import logging
import sqlite3
import threading
import uuid

from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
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

# Your Telegram Admin ID
ADMIN_CHAT_ID = 8582190375

# Render provides PORT automatically
PORT = int(os.environ.get("PORT", "10000"))

DB_NAME = "fashion_store.db"


# ==========================================================
# CHECK BOT TOKEN
# ==========================================================

if not BOT_TOKEN:
    raise RuntimeError(
        "BOT_TOKEN environment variable is missing. "
        "Please add BOT_TOKEN in Render Environment Variables."
    )


# ==========================================================
# KEEP ALIVE / HEALTH SERVER
# Render + UptimeRobot
# ==========================================================

class HealthHandler(BaseHTTPRequestHandler):

    def do_GET(self):
        path = self.path.split("?")[0]

        if path == "/health":
            response = b"OK"
            self.send_response(200)

        elif path == "/":
            response = b"MM Fashion Demo Bot is Active!"
            self.send_response(200)

        else:
            response = b"Not Found"
            self.send_response(404)

        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()

        try:
            self.wfile.write(response)
        except BrokenPipeError:
            pass

    def log_message(self, format, *args):
        return


def run_health_server():
    try:
        server = ThreadingHTTPServer(
            ("0.0.0.0", PORT),
            HealthHandler,
        )

        logger.info(
            "Health server started successfully on port %s",
            PORT,
        )

        server.serve_forever()

    except Exception:
        logger.exception("Health server failed")


# Start web server in background
health_thread = threading.Thread(
    target=run_health_server,
    daemon=True,
)

health_thread.start()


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
        "https://images.unsplash.com/photo-1534447677768-be436bb09401?w=500",
}


# ==========================================================
# DATABASE
# ==========================================================

def get_db():
    conn = sqlite3.connect(
        DB_NAME,
        timeout=30,
        check_same_thread=False,
    )

    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=30000")

    return conn


def init_db():

    conn = get_db()

    try:

        cursor = conn.cursor()

        # --------------------------------------------------
        # PRODUCTS
        # --------------------------------------------------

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

        # --------------------------------------------------
        # CART
        # --------------------------------------------------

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

        # --------------------------------------------------
        # ORDERS
        # --------------------------------------------------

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

        # --------------------------------------------------
        # SAMPLE PRODUCTS
        # --------------------------------------------------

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
                    "အရည်အသွေးကောင်းမွန်သော Cotton အထည်သား၊ ဆန်းသစ်သော Design။",
                ),

                (
                    "🧥 Classic Denim Jacket",
                    "အင်္ကျီ (Clothes)",
                    55000,
                    "မိုးရာသီနှင့် ဆောင်းရာသီအတွက် သင့်တော်သော ဂျင်းလက်ရှည်အင်္ကျီ။",
                ),

                (
                    "🧢 Streetwear Snapback Cap",
                    "ဦးထုပ် (Caps)",
                    15000,
                    "နေပူထဲသွားရန်နှင့် Fashion အတွက် သင့်တော်သော ဦးထုပ်။",
                ),

                (
                    "👟 Sport Running Shoes",
                    "ဖိနပ် (Shoes)",
                    45000,
                    "ပေါ့ပါးပြီး အပြေးလေ့ကျင့်ခန်းနှင့် ခရီးသွားရန် အကောင်းဆုံးဖိနပ်။",
                ),

                (
                    "☂️ UV Protection Umbrella",
                    "ထီး (Umbrellas)",
                    12000,
                    "နေရောင်ခြည်နှင့် မိုးဒဏ်ကို ကာကွယ်ပေးနိုင်သော အရည်အသွေးမြင့်ထီး။",
                ),
            ]

            cursor.executemany(
                """
                INSERT INTO products
                (name, category, price, description)
                VALUES (?, ?, ?, ?)
                """,
                sample_products,
            )

        conn.commit()

        logger.info("Database initialized successfully")

    except Exception:
        conn.rollback()
        logger.exception("Database initialization failed")
        raise

    finally:
        conn.close()


init_db()


# ==========================================================
# MAIN MENU
# ==========================================================

def get_main_menu():

    keyboard = [

        [
            "🛍️ ပစ္စည်းများကြည့်ရန်",
            "🛒 My Cart (ခြင်းတောင်း)",
        ],

        [
            "📦 Order Status စစ်ဆေးရန်",
            "📞 ဆက်သွယ်ရန် / Admin",
        ],

    ]

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True,
    )


# ==========================================================
# START
# ==========================================================

async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    text = (
        "🌟 *MM Fashion Store Demo Bot မှ ကြိုဆိုပါတယ်* 🌟\n\n"

        "ဤ Bot သည် Online Shop များအတွက် "
        "အသင့်သုံးနိုင်သော E-Commerce Telegram Bot Demo ဖြစ်ပါသည်။\n\n"

        "🛍️ ပစ္စည်းများကို ကြည့်ရှုနိုင်ပါသည်။\n"
        "🛒 Cart ထဲထည့်နိုင်ပါသည်။\n"
        "📦 Order တင်နိုင်ပါသည်။\n"
        "🔎 Order Status စစ်နိုင်ပါသည်။\n\n"

        "အောက်ပါ Menu ကို အသုံးပြုပါ 👇"
    )

    await update.message.reply_text(
        text,
        reply_markup=get_main_menu(),
        parse_mode="Markdown",
    )


# ==========================================================
# SHOW CATEGORIES
# ==========================================================

async def show_categories(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT DISTINCT category
            FROM products
            ORDER BY category
            """
        )

        categories = cursor.fetchall()

    finally:
        conn.close()

    keyboard = [
        [
            InlineKeyboardButton(
                cat[0],
                callback_data=f"cat_{cat[0]}",
            )
        ]
        for cat in categories
    ]

    await update.message.reply_text(
        "📂 *လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ* 👇",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


# ==========================================================
# CATEGORY CALLBACK
# ==========================================================

async def category_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    category = query.data.replace("cat_", "", 1)

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, price
            FROM products
            WHERE category = ?
            ORDER BY id
            """,
            (category,),
        )

        products = cursor.fetchall()

    finally:
        conn.close()

    keyboard = []

    for product in products:

        keyboard.append(
            [
                InlineKeyboardButton(
                    f"👁️ {product[1]} - {product[2]:,} MMK",
                    callback_data=f"prod_{product[0]}",
                )
            ]
        )

    keyboard.append(
        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားများသို့ ပြန်ရန်",
                callback_data="back_to_cats",
            )
        ]
    )

    await query.edit_message_text(
        f"🏷️ *{category} ထဲမှ ပစ္စည်းများ*\n\n"
        "ကြည့်လိုသော ပစ္စည်းကို ရွေးချယ်ပါ 👇",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


# ==========================================================
# PRODUCT DETAIL
# ==========================================================

async def product_detail_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    # ------------------------------------------------------
    # BACK TO CATEGORIES
    # ------------------------------------------------------

    if query.data == "back_to_cats":

        conn = get_db()

        try:

            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT DISTINCT category
                FROM products
                ORDER BY category
                """
            )

            categories = cursor.fetchall()

        finally:
            conn.close()

        keyboard = [
            [
                InlineKeyboardButton(
                    cat[0],
                    callback_data=f"cat_{cat[0]}",
                )
            ]
            for cat in categories
        ]

        await query.edit_message_text(
            "📂 *လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ* 👇",
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )

        return

    # ------------------------------------------------------
    # PRODUCT
    # ------------------------------------------------------

    try:
        prod_id = int(
            query.data.replace("prod_", "", 1)
        )
    except ValueError:
        return

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id, name, price, description
            FROM products
            WHERE id = ?
            """,
            (prod_id,),
        )

        prod = cursor.fetchone()

    finally:
        conn.close()

    if not prod:
        await query.message.reply_text(
            "❌ ပစ္စည်းကို ရှာမတွေ့ပါ။"
        )
        return

    product_name = prod[1]

    photo_url = PRODUCT_IMAGES.get(
        product_name,
        "https://images.unsplash.com/photo-1441986300917-64674bd600d8?w=500",
    )

    caption = (
        f"✨ *{product_name}*\n\n"
        f"💰 ဈေးနှုန်း: `{prod[2]:,}` MMK\n\n"
        f"📝 အသေးစိတ်:\n{prod[3]}\n\n"
        "ဝယ်ယူလိုပါက အောက်ပါခလုတ်ကို နှိပ်ပါ 👇"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛒 ခြင်းတောင်းထဲသို့ ထည့်မည်",
                callback_data=f"add_{prod[0]}",
            )
        ],

        [
            InlineKeyboardButton(
                "🔙 အမျိုးအစားသို့ ပြန်ရန်",
                callback_data="back_to_cats",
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
            parse_mode="Markdown",
        )

    except Exception:

        logger.exception(
            "Failed to send product image"
        )

        await context.bot.send_message(
            chat_id=query.from_user.id,
            text=caption,
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode="Markdown",
        )


# ==========================================================
# ADD TO CART
# ==========================================================

async def add_to_cart_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    prod_id = int(
        query.data.replace("add_", "", 1)
    )

    user_id = query.from_user.id

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT id
            FROM products
            WHERE id = ?
            """,
            (prod_id,),
        )

        if not cursor.fetchone():

            await query.answer(
                "❌ ပစ္စည်းမရှိတော့ပါ။",
                show_alert=True,
            )

            return

        cursor.execute(
            """
            SELECT quantity
            FROM cart
            WHERE user_id = ?
            AND product_id = ?
            """,
            (user_id, prod_id),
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
                (user_id, prod_id),
            )

        else:

            cursor.execute(
                """
                INSERT INTO cart
                (user_id, product_id, quantity)
                VALUES (?, ?, 1)
                """,
                (user_id, prod_id),
            )

        conn.commit()

    except Exception:

        conn.rollback()

        logger.exception(
            "Failed to add item to cart"
        )

        await query.answer(
            "❌ Error ဖြစ်သွားပါတယ်။",
            show_alert=True,
        )

        return

    finally:
        conn.close()

    await query.answer(
        "✅ ပစ္စည်းကို Cart ထဲထည့်ပြီးပါပြီ!",
        show_alert=True,
    )


# ==========================================================
# VIEW CART
# ==========================================================

async def view_cart(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    user_id = update.message.from_user.id

    conn = get_db()

    try:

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
            (user_id,),
        )

        items = cursor.fetchall()

    finally:
        conn.close()

    if not items:

        await update.message.reply_text(
            "🛒 သင့် Cart ထဲတွင် ပစ္စည်းမရှိသေးပါ။"
        )

        return

    text = "🛒 *သင့် Cart ထဲရှိ ပစ္စည်းများ*\n\n"

    total = 0

    for index, item in enumerate(items, 1):

        subtotal = item[1] * item[2]

        total += subtotal

        text += (
            f"{index}. {item[0]}\n"
            f"   × {item[2]} = `{subtotal:,}` MMK\n\n"
        )

    text += (
        "━━━━━━━━━━━━━━━━\n"
        f"💵 *စုစုပေါင်း: `{total:,}` MMK*"
    )

    keyboard = [

        [
            InlineKeyboardButton(
                "🛍️ ငွေချေမည် (Checkout)",
                callback_data="checkout",
            )
        ],

        [
            InlineKeyboardButton(
                "🗑️ Cart ရှင်းမည်",
                callback_data="clear_cart",
            )
        ],

    ]

    await update.message.reply_text(
        text,
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


# ==========================================================
# CART ACTIONS
# ==========================================================

async def cart_actions_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id

    if query.data == "clear_cart":

        conn = get_db()

        try:

            cursor = conn.cursor()

            cursor.execute(
                "DELETE FROM cart WHERE user_id = ?",
                (user_id,),
            )

            conn.commit()

        finally:
            conn.close()

        await query.edit_message_text(
            "🗑️ Cart ကို ရှင်းလင်းပြီးပါပြီ။"
        )


# ==========================================================
# CHECKOUT START
# ==========================================================

async def checkout_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    user_id = query.from_user.id

    # Check cart first
    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT COUNT(*)
            FROM cart
            WHERE user_id = ?
            """,
            (user_id,),
        )

        count = cursor.fetchone()[0]

    finally:
        conn.close()

    if count == 0:

        await query.message.reply_text(
            "❌ Cart ထဲမှာ ပစ္စည်းမရှိတော့ပါ။"
        )

        return ConversationHandler.END

    context.user_data.clear()

    keyboard = [
        [
            InlineKeyboardButton(
                "❌ Cancel",
                callback_data="cancel_checkout",
            )
        ]
    ]

    await query.message.reply_text(
        "👤 *Checkout စတင်ပါပြီ*\n\n"
        "သင့်နာမည် အပြည့်အစုံကို ရေးပေးပါ။",
        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )

    return NAME


# ==========================================================
# GET NAME
# ==========================================================

async def get_name(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    name = update.message.text.strip()

    if len(name) < 2:

        await update.message.reply_text(
            "❌ နာမည်ကို မှန်ကန်စွာ ရေးပေးပါ။"
        )

        return NAME

    context.user_data["customer_name"] = name

    await update.message.reply_text(
        "📱 ဆက်သွယ်ရန် ဖုန်းနံပါတ်ကို ရေးပေးပါ။"
    )

    return PHONE


# ==========================================================
# GET PHONE
# ==========================================================

async def get_phone(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    phone = update.message.text.strip()

    if len(phone) < 6:

        await update.message.reply_text(
            "❌ ဖုန်းနံပါတ်ကို မှန်ကန်စွာ ရေးပေးပါ။"
        )

        return PHONE

    context.user_data["phone"] = phone

    await update.message.reply_text(
        "🏠 ပစ္စည်းပို့ပေးရမည့် လိပ်စာအပြည့်အစုံကို ရေးပေးပါ။"
    )

    return ADDRESS


# ==========================================================
# GET ADDRESS + CREATE ORDER
# ==========================================================

async def get_address(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    address = update.message.text.strip()

    if len(address) < 5:

        await update.message.reply_text(
            "❌ လိပ်စာကို အပြည့်အစုံ ရေးပေးပါ။"
        )

        return ADDRESS

    user_id = update.message.from_user.id

    context.user_data["address"] = address

    conn = get_db()

    try:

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
            (user_id,),
        )

        items = cursor.fetchall()

        if not items:

            await update.message.reply_text(
                "❌ Cart ထဲတွင် ပစ္စည်းမရှိတော့ပါ။",
                reply_markup=get_main_menu(),
            )

            return ConversationHandler.END

        total_price = sum(
            item[1] * item[2]
            for item in items
        )

        # Unique Order ID
        order_id = (
            "MFS-"
            + datetime.now().strftime("%Y%m%d")
            + "-"
            + uuid.uuid4().hex[:6].upper()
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
                current_date,
            ),
        )

        # Clear cart after successful order
        cursor.execute(
            """
            DELETE FROM cart
            WHERE user_id = ?
            """,
            (user_id,),
        )

        conn.commit()

    except Exception:

        conn.rollback()

        logger.exception(
            "Failed to create order"
        )

        await update.message.reply_text(
            "❌ Order တင်ရာတွင် Error ဖြစ်သွားပါတယ်။ "
            "ခဏနေပြီး ပြန်ကြိုးစားပါ။",
            reply_markup=get_main_menu(),
        )

        return ConversationHandler.END

    finally:
        conn.close()

    # ------------------------------------------------------
    # CUSTOMER MESSAGE
    # ------------------------------------------------------

    await update.message.reply_text(

        f"✅ *Order တင်ခြင်း အောင်မြင်ပါပြီ!*\n\n"

        f"📌 Order ID: `{order_id}`\n"
        f"💵 စုစုပေါင်း: `{total_price:,}` MMK\n"
        f"📦 Status: *Pending 🟡*\n\n"

        "Admin မှ Order ကို စစ်ဆေးပြီး "
        "ပစ္စည်းပို့ဆောင်ပေးပါမည်။\n\n"
        "ကျေးဇူးတင်ပါတယ် ❤️",

        reply_markup=get_main_menu(),
        parse_mode="Markdown",
    )

    # ------------------------------------------------------
    # ADMIN MESSAGE
    # ------------------------------------------------------

    admin_text = (

        "🚨 *NEW FASHION STORE ORDER*\n\n"

        f"📌 Order ID: `{order_id}`\n"
        f"👤 နာမည်: {context.user_data['customer_name']}\n"
        f"📱 ဖုန်း: {context.user_data['phone']}\n"
        f"🏠 လိပ်စာ: {context.user_data['address']}\n"
        f"💵 ကျသင့်ငွေ: `{total_price:,}` MMK\n"
        "📦 Status: *Pending 🟡*"

    )

    try:

        await context.bot.send_message(
            chat_id=ADMIN_CHAT_ID,
            text=admin_text,
            parse_mode="Markdown",
        )

    except Exception:

        logger.exception(
            "Failed to send order notification to admin"
        )

    context.user_data.clear()

    return ConversationHandler.END


# ==========================================================
# CANCEL CHECKOUT
# ==========================================================

async def cancel_checkout(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    context.user_data.clear()

    await query.message.reply_text(
        "❌ Checkout ကို Cancel လုပ်ပြီးပါပြီ။",
        reply_markup=get_main_menu(),
    )

    return ConversationHandler.END


# ==========================================================
# CANCEL COMMAND
# ==========================================================

async def cancel_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    context.user_data.clear()

    await update.message.reply_text(
        "❌ လုပ်ဆောင်မှုကို Cancel လုပ်ပြီးပါပြီ။",
        reply_markup=get_main_menu(),
    )

    return ConversationHandler.END


# ==========================================================
# ORDER STATUS
# ==========================================================

async def order_status_start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    await update.message.reply_text(
        "📦 သင့် Order ID ကို ရေးပေးပါ။\n\n"
        "ဥပမာ:\n"
        "`MFS-20260810-A1B2C3`",
        parse_mode="Markdown",
    )


async def order_status_callback(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    query = update.callback_query

    await query.answer()

    order_id = query.data.replace(
        "status_",
        "",
        1,
    )

    user_id = query.from_user.id

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                order_id,
                total_price,
                status,
                created_date
            FROM orders
            WHERE order_id = ?
            AND user_id = ?
            """,
            (order_id, user_id),
        )

        order = cursor.fetchone()

    finally:
        conn.close()

    if not order:

        await query.message.reply_text(
            "❌ Order မတွေ့ပါ။"
        )

        return

    await query.message.reply_text(

        "📦 *Order Status*\n\n"

        f"📌 Order ID: `{order[0]}`\n"
        f"💵 Total: `{order[1]:,}` MMK\n"
        f"📦 Status: *{order[2]}*\n"
        f"🕐 Date: `{order[3]}`",

        parse_mode="Markdown",
    )


# ==========================================================
# FIND ORDER BY TEXT
# ==========================================================

async def order_status_text(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    order_id = update.message.text.strip().upper()

    user_id = update.message.from_user.id

    if not order_id.startswith("MFS-"):

        await update.message.reply_text(
            "❌ Order ID ပုံစံမမှန်ပါ။\n\n"
            "ဥပမာ: `MFS-20260810-A1B2C3`",
            parse_mode="Markdown",
        )

        return

    conn = get_db()

    try:

        cursor = conn.cursor()

        cursor.execute(
            """
            SELECT
                order_id,
                total_price,
                status,
                created_date
            FROM orders
            WHERE order_id = ?
            AND user_id = ?
            """,
            (order_id, user_id),
        )

        order = cursor.fetchone()

    finally:
        conn.close()

    if not order:

        await update.message.reply_text(
            "❌ သင့် Account နဲ့ဆိုင်သော "
            "Order ID မတွေ့ပါ။"
        )

        return

    await update.message.reply_text(

        "📦 *Order Status*\n\n"

        f"📌 Order ID: `{order[0]}`\n"
        f"💵 Total: `{order[1]:,}` MMK\n"
        f"📦 Status: *{order[2]}*\n"
        f"🕐 Date: `{order[3]}`",

        parse_mode="Markdown",
    )


# ==========================================================
# CONTACT / ADMIN
# ==========================================================

async def support_contact(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):

    keyboard = [

        [
            InlineKeyboardButton(
                "👨‍💻 Developer / Admin",
                url="https://t.me/superraizo7",
            )
        ]

    ]

    await update.message.reply_text(

        "📞 *MM Fashion Demo Bot Support*\n\n"

        "Bot တည်ဆောက်ခြင်း၊ Custom Bot မှာယူခြင်း "
        "သို့မဟုတ် Demo နှင့်ပတ်သက်ပြီး မေးမြန်းလိုပါက "
        "အောက်ပါခလုတ်မှ ဆက်သွယ်နိုင်ပါသည်။",

        reply_markup=InlineKeyboardMarkup(keyboard),
        parse_mode="Markdown",
    )


# ==========================================================
# ERROR HANDLER
# ==========================================================

async def error_handler(
    update: object,
    context: ContextTypes.DEFAULT_TYPE,
):

    logger.error(
        "Exception while handling update:",
        exc_info=context.error,
    )


# ==========================================================
# MAIN
# ==========================================================

def main():

    logger.info(
        "Starting MM Fashion Store Demo Bot..."
    )

    app = (
        Application.builder()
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
                pattern=r"^checkout$",
            )
        ],

        states={

            NAME: [
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND,
                    get_name,
                )
            ],

            PHONE: [
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND,
                    get_phone,
                )
            ],

            ADDRESS: [
                MessageHandler(
                    filters.TEXT
                    & ~filters.COMMAND,
                    get_address,
                )
            ],

        },

        fallbacks=[

            CommandHandler(
                "cancel",
                cancel_command,
            ),

            CallbackQueryHandler(
                cancel_checkout,
                pattern=r"^cancel_checkout$",
            ),

        ],

        allow_reentry=True,
    )

    # ======================================================
    # COMMANDS
    # ======================================================

    app.add_handler(
        CommandHandler(
            "start",
            start,
        )
    )

    app.add_handler(
        CommandHandler(
            "cancel",
            cancel_command,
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
            show_categories,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^🛒 My Cart \(ခြင်းတောင်း\)$"
            ),
            view_cart,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^📦 Order Status စစ်ဆေးရန်$"
            ),
            order_status_start,
        )
    )

    app.add_handler(
        MessageHandler(
            filters.Regex(
                r"^📞 ဆက်သွယ်ရန် / Admin$"
            ),
            support_contact,
        )
    )

    # ======================================================
    # CALLBACKS
    # ======================================================

    app.add_handler(
        CallbackQueryHandler(
            category_callback,
            pattern=r"^cat_",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            product_detail_callback,
            pattern=r"^(prod_|back_to_cats)",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            add_to_cart_callback,
            pattern=r"^add_",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            cart_actions_callback,
            pattern=r"^clear_cart$",
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            order_status_callback,
            pattern=r"^status_",
        )
    )

    # ======================================================
    # CHECKOUT HANDLER
    # ======================================================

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
    # START BOT
    # ======================================================

    logger.info(
        "MM Fashion Store Demo Bot started successfully."
    )

    app.run_polling(
        drop_pending_updates=True,
        allowed_updates=Update.ALL_TYPES,
    )


# ==========================================================
# ENTRY POINT
# ==========================================================

if __name__ == "__main__":
    main()
