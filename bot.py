import os
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo, Update
from telegram.ext import Application, CommandHandler, ContextTypes

TOKEN = os.getenv("BOT_TOKEN", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not WEBAPP_URL.startswith("https://"):
        await update.message.reply_text(
            "Mini App ещё не настроен. Добавьте публичный HTTPS-адрес в WEBAPP_URL."
        )
        return
    keyboard = [[InlineKeyboardButton(
        "Открыть GAME MARKET", web_app=WebAppInfo(url=WEBAPP_URL)
    )]]
    await update.message.reply_text(
        "GAME MARKET\nПокупайте и продавайте игровые товары.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

def main():
    if not TOKEN:
        raise RuntimeError("Set BOT_TOKEN in environment")
    app = Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.run_polling()

if __name__ == "__main__":
    main()
