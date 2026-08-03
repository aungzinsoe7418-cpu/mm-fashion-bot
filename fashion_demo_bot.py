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


# ==========================================================
# KEEP ALIVE SERVER (Render အတွက် Background Web Server)
# ==========================================================

class SimpleHTTPRequestHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"MM Fashion Demo Bot is Active!")
        
    def log_message(self, format, *args):
        return


def run_server():
    port = int(os.environ.get("PORT", 8080))
    server = HTTPServer(("0.0.0.0", port), SimpleHTTPRequestHandler)
    logging.info(f"Keep Alive Server Running on port {port}")
    server.serve_forever()


threading.Thread(target=run_server, daemon=True).start()


# ==========================================================
# CONFIGURATION
# ==========================================================

BOT_TOKEN = os.environ.get(
    "BOT_TOKEN",
    "8912157146:AAEjdIl3Dy36mey4GJenjrCypNOq9TLSK4o"
)

ADMIN_CHAT_ID = 8582190375


# ==========================================================
# CONVERSATION STATES (Checkout အတွက်)
# ==========================================================
NAME, PHONE, ADDRESS = range(3)


# ==========================================================
# PRODUCT IMAGES MAPPING
# ==========================================================
PRODUCT_IMAGES = {
    "👕 Premium Oversize T-Shirt": "https://images.unsplash.com/photo-1521572267360-ee0c2909d518?w=500",
    "🧥 Classic Denim Jacket": "https://images.unsplash.com/photo-1551028719-00167b16eac5?w=500",
    "🧢 Streetwear Snapback Cap": "https://images.unsplash.com/photo-1588850561407-ed78c282e89b?w=500",
    "👟 Sport Running Shoes": "https://images.unsplash.com/photo-1542291026-7eec264c27ff?w=500",
    "☂️ UV Protection Umbrella": "https://images.unsplash.com/photo-1534447677768-be436bb09401?w=500"
}


# ==========================================================
# DATABASE INITIALIZATION
# ==========================================================

DB_NAME = "fashion_store.db"

def get_db():
    return sqlite3.connect(DB_NAME, check_same_thread=False)

def init_db():
    conn = get_db()
    cursor = conn.cursor()
    
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            category TEXT,
            price INTEGER,
            description TEXT
        )
        """
    )
    
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS cart (
            user_id INTEGER,
            product_id INTEGER,
            quantity INTEGER
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            user_id INTEGER,
            customer_name TEXT,
            phone TEXT,
            address TEXT,
            total_price INTEGER,
            status TEXT,
            created_date TEXT
        )
        """
    )
    
    cursor.execute("SELECT COUNT(*) FROM products")
    if cursor.fetchone()[0] == 0:
        sample_products = [
            ("👕 Premium Oversize T-Shirt", "အင်္ကျီ (Clothes)", 25000, "ጥራትကောင်းမွန်သော Cotton အထည်သား၊ ဆန်းသစ်သော Design။"),
            ("🧥 Classic Denim Jacket", "အင်္ကျီ (Clothes)", 55000, "မိုးရာသီနှင့် ဆောင်းရာသီတို့အတွက် အထူးသင့်လျော်သော ဂျင်းလက်ရှည်အင်္ကျီ။"),
            ("🧢 Streetwear Snapback Cap", "ဦးထုပ် (Caps)", 15000, "နေပူထဲသွားရန်နှင့် Fashion အတွက် မျက်နှာလိုက်သော ဦးထုပ်။"),
            ("👟 Sport Running Shoes", "ဖိနပ် (Shoes)", 45000, "ပေါ့ပါးပြီး အပြေးလေ့ကျင့်ခန်းနှင့် ခရီးသွားရန် အကောင်းဆုံးဖိနပ်။"),
            ("☂️ UV Protection Umbrella", "ထီး (Umbrellas)", 12000, "နေရောင်ခြည်ဒဏ်နှင့် မိုးဒဏ်ကို ကာကွယ်ပေးနိုင်သော အရည်အသွေးမြင့်ထီး။")
        ]
        cursor.executemany("INSERT INTO products (name, category, price, description) VALUES (?, ?, ?, ?)", sample_products)
        conn.commit()
        
    conn.close()

init_db()


# ==========================================================
# MAIN MENU KEYBOARD
# ==========================================================

def get_main_menu():
    keyboard = [
        ["🛍️ ပစ္စည်းများကြည့်ရန်", "🛒 My Cart (ခြင်းတောင်း)"],
        ["📦 Order Status စစ်ဆေးရန်", "📞 ဆက်သွယ်ရန် / Admin"]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)


# ==========================================================
# /START COMMAND
# ==========================================================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = (
        "🌟 **MM Fashion Store (Demo Bot) မှ ကြိုဆိုပါတယ်** 🌟\n\n"
        "ဤ Bot သည် Online Shop များအတွက် အသင့်သုံးနိုင်သော E-Commerce Telegram Bot Demo ဖြစ်ပါသည်။\n\n"
        "အောက်ပါ Menu များကို အသုံးပြု၍ အင်္ကျီ၊ ဖိနပ်၊ ဦးထုပ် နှင့် ထီးများကို ပုံနှင့်တကွ စမ်းသပ် ဝယ်ယူကြည့်ရှုနိုင်ပါသည် 👇"
    )
    await update.message.reply_text(
        text,
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )


# ==========================================================
# SHOW CATEGORIES & PRODUCTS (WITH PHOTO)
# ==========================================================

async def show_categories(update: Update, context: ContextTypes.DEFAULT_TYPE):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT DISTINCT category FROM products")
    categories = cursor.fetchall()
    conn.close()

    keyboard = []
    for cat in categories:
        keyboard.append([InlineKeyboardButton(cat[0], callback_data=f"cat_{cat[0]}")])
    
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text("📂 **ကျေးဇူးပြု၍ လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ -**", reply_markup=reply_markup, parse_mode="Markdown")


async def category_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    category = query.data.replace("cat_", "")
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price FROM products WHERE category = ?", (category,))
    products = cursor.fetchall()
    conn.close()

    keyboard = []
    for p in products:
        keyboard.append([InlineKeyboardButton(f"👁️ {p[1]} - {p[2]:,} MMK", callback_data=f"prod_{p[0]}")])
    
    keyboard.append([InlineKeyboardButton("🔙 အမျိုးအစားများသို့ ပြန်သွားရန်", callback_data="back_to_cats")])
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await query.edit_message_text(f"🏷️ **{category} ထဲမှ ပစ္စည်းများ:**\nကျေးဇူးပြု၍ ကြည့်လိုသော ပစ္စည်းကို နှိပ်ပါ 👇", reply_markup=reply_markup, parse_mode="Markdown")


async def product_detail_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    if query.data == "back_to_cats":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("SELECT DISTINCT category FROM products")
        categories = cursor.fetchall()
        conn.close()
        keyboard = [[InlineKeyboardButton(cat[0], callback_data=f"cat_{cat[0]}")] for cat in categories]
        await query.edit_message_text("📂 **ကျေးဇူးပြု၍ လိုချင်သော ပစ္စည်းအမျိုးအစားကို ရွေးချယ်ပါ -**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")
        return

    prod_id = int(query.data.replace("prod_", ""))
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT id, name, price, description FROM products WHERE id = ?", (prod_id,))
    prod = cursor.fetchone()
    conn.close()

    if prod:
        product_name = prod[1]
        photo_url = PRODUCT_IMAGES.get(product_name, "https://images.unsplash.com/photo-1441986300917-64674bd600d8?w=500")
        
        caption = (
            f"✨ **{product_name}**\n\n"
            f"💰 ဈေးနှုန်း: `{prod[2]:,}` MMK\n"
            f"📝 အသေးစိတ်: {prod[3]}\n\n"
            f"ဝယ်ယူလိုပါက အောက်ပါခလုတ်ကို နှိပ်ပါ 👇"
        )
        
        keyboard = [
            [InlineKeyboardButton("🛒 ခြင်းတောင်းထဲသို့ ထည့်မည်", callback_data=f"add_{prod[0]}")],
            [InlineKeyboardButton("🔙 အမျိုးအစားသို့ ပြန်ရန်", callback_data="back_to_cats")]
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


async def add_to_cart_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    prod_id = int(query.data.replace("add_", ""))
    user_id = query.from_user.id
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT quantity FROM cart WHERE user_id = ? AND product_id = ?", (user_id, prod_id))
    item = cursor.fetchone()
    
    if item:
        cursor.execute("UPDATE cart SET quantity = quantity + 1 WHERE user_id = ? AND product_id = ?", (user_id, prod_id))
    else:
        cursor.execute("INSERT INTO cart (user_id, product_id, quantity) VALUES (?, ?, 1)", (user_id, prod_id))
        
    conn.commit()
    conn.close()
    
    await query.answer("✅ ပစ္စည်းကို ခြင်းတောင်းထဲသို့ ထည့်ပြီးပါပြီ!", show_alert=True)


# ==========================================================
# VIEW CART & CHECKOUT
# ==========================================================

async def view_cart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT p.name, p.price, c.quantity, p.id
        FROM cart c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = ?
        """,
        (user_id,)
    )
    items = cursor.fetchall()
    conn.close()
    
    if not items:
        await update.message.reply_text("🛒 သင့်ခြင်းတောင်း (Cart) ထဲတွင် ပစ္စည်းမရှိသေးပါ။")
        return
        
    text = "🛒 **သင့်ခြင်းတောင်းထဲရှိ ပစ္စည်းများ:**\n\n"
    total = 0
    for idx, item in enumerate(items, 1):
        subtotal = item[1] * item[2]
        total += subtotal
        text += f"{idx}. {item[0]} x {item[2]} = `{subtotal:,}` MMK\n"
        
    text += f"\n--------------------\n💵 **စုစုပေါင်း ကျသင့်ငွေ:** `{total:,}` MMK"
    
    keyboard = [
        [InlineKeyboardButton("🛍️ ငွေချေမည် (Checkout)", callback_data="checkout")],
        [InlineKeyboardButton("🗑️ ခြင်းတောင်းရှင်းလင်းမည်", callback_data="clear_cart")]
    ]
    await update.message.reply_text(text, reply_markup=InlineKeyboardMarkup(keyboard), parse_mode="Markdown")


async def cart_actions_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    
    if query.data == "clear_cart":
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
        conn.commit()
        conn.close()
        await query.edit_message_text("🗑️ ခြင်းတောင်းကို ရှင်းလင်းပြီးပါပြီ။")


# ==========================================================
# ORDER CONVERSATION (Checkout Process)
# ==========================================================

async def checkout_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await query.message.reply_text("👤 ကျေးဇူးပြု၍ သင့်နာမည် အပြည့်အစုံကို ရေးပေးပါ။")
    return NAME

async def get_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["customer_name"] = update.message.text
    await update.message.reply_text("📱 ဆက်သွယ်ရန် ဖုန်းနံပါတ်ကို ရေးပေးပါ။")
    return PHONE

async def get_phone(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["phone"] = update.message.text
    await update.message.reply_text("🏠 ပစ္စည်းပို့ပေးရမည့် လိပ်စာအပြည့်အစုံကို ရေးပေးပါ။")
    return ADDRESS

async def get_address(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.message.from_user.id
    context.user_data["address"] = update.message.text
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute(
        """
        SELECT p.name, p.price, c.quantity
        FROM cart c
        JOIN products p ON c.product_id = p.id
        WHERE c.user_id = ?
        """,
        (user_id,)
    )
    items = cursor.fetchall()
    
    if not items:
        await update.message.reply_text("❌ ခြင်းတောင်းထဲတွင် ပစ္စည်းမရှိတော့ပါ။")
        conn.close()
        return ConversationHandler.END
        
    total_price = sum(item[1] * item[2] for item in items)
    order_id = f"MFS-{datetime.now().strftime('%Y%m%d%H%M%S')}"
    current_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    cursor.execute(
        """
        INSERT INTO orders (order_id, user_id, customer_name, phone, address, total_price, status, created_date)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            order_id, user_id,
            context.user_data["customer_name"],
            context.user_data["phone"],
            context.user_data["address"],
            total_price, "Pending 🟡", current_date
        )
    )
    
    cursor.execute("DELETE FROM cart WHERE user_id = ?", (user_id,))
    conn.commit()
    conn.close()
    
    await update.message.reply_text(
        f"✅ **Order တင်ခြင်း အောင်မြင်ပါပြီ!**\n\n"
        f"📌 Order ID: `{order_id}`\n"
        f"💵 စုစုပေါင်း: `{total_price:,}` MMK\n\n"
        "Admin မှ Order ကို စစ်ဆေးပြီး ပစ္စည်းပို့ဆောင်ပေးပါမည်။ ကျေးဇူးတင်ပါသည်။",
        reply_markup=get_main_menu(),
        parse_mode="Markdown"
    )
    
    admin_text = (
        f"🚨 **NEW FASHION STORE ORDER!**\n\n"
        f"📌 Order ID: `{order_id}`\n"
        f"👤 နာမည်: {context.user_data['customer_name']}\n"
        f"📱 ဖုန်း: {context.user_data['phone']}\n"
        f"🏠 လိပ်စာ: {context.user_data['address']}\n"
        f"💵 ကျသင့်ငွေ: `{total_price:,}` MMK"
    )
    try:
        await context.bot.send_message(chat_id=ADMIN_CHAT_ID, text=admin_text, parse_mode="Markdown")
    except Exception as e:
        logging.error(e)
        
    return ConversationHandler.END


# ==========================================================
# SUPPORT & CONTACT
# ==========================================================

async def support_contact(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("👨‍💻 ဆက်သွယ်ရန် Developer / Admin", url="https://t.me/superraizo7")]]
    await update.message.reply_text(
        "📞 ဤ Demo Bot နှင့်ပတ်သက်၍ မေးမြန်းလိုသည်များကို အောက်ပါခလုတ်မှတစ်ဆင့် တိုက်ရိုက် ဆက်သွယ်နိုင်ပါသည် -",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


# ==========================================================
# MAIN DISPATCHER
# ==========================================================

def main():
    app = Application.builder().token(BOT_TOKEN).build()

    checkout_handler = ConversationHandler(
        entry_points=[CallbackQueryHandler(checkout_start, pattern="^checkout$")],
        states={
            NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_name)],
            PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_phone)],
            ADDRESS: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_address)]
        },
        fallbacks=[]
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(MessageHandler(filters.Regex("^🛍️ ပစ္စည်းများကြည့်ရန်$"), show_categories))
    app.add_handler(MessageHandler(filters.Regex("^🛒 My Cart \(ခြင်းတောင်း\)$"), view_cart))
    app.add_handler(MessageHandler(filters.Regex("^📞 ဆက်သွယ်ရန် / Admin$"), support_contact))
    
    app.add_handler(CallbackQueryHandler(category_callback, pattern="^cat_"))
    app.add_handler(CallbackQueryHandler(product_detail_callback, pattern="^(prod_|back_to_cats)"))
    app.add_handler(CallbackQueryHandler(add_to_cart_callback, pattern="^add_"))
    app.add_handler(CallbackQueryHandler(cart_actions_callback, pattern="^(clear_cart)$"))
    
    app.add_handler(checkout_handler)

    print("MM Fashion Store Demo Bot Started Successfully...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
  
