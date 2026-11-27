import os, time, threading
from collections import defaultdict, deque
from flask import Flask
from telegram import Update, ChatPermissions
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters
import google.generativeai as genai

TOKEN = os.environ.get("9175032735:AAE9bbsCD0LIQevliOuhmBzUZhbBXiftIDw")
GEMINI_KEY = os.environ.get("AQ.Ab8RN6IClGPgA36hNNxzQDDDHlKK19V2vLKQ4Q-yzX_BWV8zZQ")
genai.configure(api_key=GEMINI_KEY)
model = genai.GenerativeModel("gemini-1.5-flash")

# Web server để Render không tắt bot
app = Flask(__name__)
@app.route("/")
def home():
    return "Bot dang chay!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
threading.Thread(target=run_web, daemon=True).start()

# Chống spam: 5 tin trong 10 giây = mute 5 phút
spam_data = defaultdict(deque)
SPAM_LIMIT = 5
SPAM_TIME = 10
MUTE_TIME = 300

SYSTEM_PROMPT = """
Bạn là Xuân Bắc, bot AI trong group Telegram Việt Nam.
Nói chuyện tự nhiên, hài hước, ngắn gọn, dùng tiếng Việt, xưng hô thoải mái như bạn bè.
Không nói dài dòng, trả lời dưới 3 câu trừ khi người ta hỏi sâu.
"""

async def ai_reply(text):
    try:
        r = model.generate_content(SYSTEM_PROMPT + f"\nNgười dùng: {text}\nXuân Bắc:")
        return r.text
    except Exception as e:
        return "Lag tí, hỏi lại đi bro."

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Tao là Xuân Bắc đây, tag tao hoặc rep tin nhắn tao để nói chuyện. Spam là tao mute đấy!")

async def check_spam(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or update.message.chat.type == "private":
        return False
    user_id = update.effective_user.id
    now = time.time()
    q = spam_data[user_id]
    q.append(now)
    while q and now - q[0] > SPAM_TIME:
        q.popleft()
    if len(q) >= SPAM_LIMIT:
        try:
            await context.bot.restrict_chat_member(
                update.effective_chat.id, user_id,
                permissions=ChatPermissions(can_send_messages=False),
                until_date=int(now + MUTE_TIME)
            )
            await update.message.reply_text(f"@{update.effective_user.username or update.effective_user.first_name} spam quá, mute 5 phút cho chừa!")
            spam_data[user_id].clear()
            return True
        except:
            await update.message.reply_text("Spam quá mà tao không có quyền mute, cho tao quyền admin đi!")
            spam_data[user_id].clear()
            return True
    return False

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return
    if await check_spam(update, context):
        return
    text = update.message.text
    bot_username = (await context.bot.get_me()).username
    is_private = update.message.chat.type == "private"
    is_mentioned = f"@{bot_username}" in text
    is_reply = update.message.reply_to_message and update.message.reply_to_message.from_user.id == context.bot.id

    # Chỉ trả lời khi chat riêng, bị tag, hoặc bị rep. Còn lại thì im để đỡ spam group
    if is_private or is_mentioned or is_reply:
        clean = text.replace(f"@{bot_username}", "").strip()
        if not clean:
            await update.message.reply_text("Gọi gì tao đấy?")
            return
        rep = await ai_reply(clean)
        await update.message.reply_text(rep)

async def mute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        await update.message.reply_text("Rep vào tin nhắn thằng muốn mute rồi gõ /mute")
        return
    try:
        await context.bot.restrict_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id, permissions=ChatPermissions(can_send_messages=False))
        await update.message.reply_text("Mute rồi nhé!")
    except:
        await update.message.reply_text("Tao không có quyền admin!")

async def unmute_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message.reply_to_message:
        return
    try:
        await context.bot.restrict_chat_member(update.effective_chat.id, update.message.reply_to_message.from_user.id, permissions=ChatPermissions(can_send_messages=True, can_send_media_messages=True, can_send_other_messages=True, can_add_web_page_previews=True))
        await update.message.reply_text("Mở mute rồi!")
    except:
        await update.message.reply_text("Không mở được!")

if __name__ == "__main__":
    app_bot = ApplicationBuilder().token(TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CommandHandler("mute", mute_cmd))
    app_bot.add_handler(CommandHandler("unmute", unmute_cmd))
    app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    print("Bot dang chay...")
    app_bot.run_polling()
