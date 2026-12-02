import os
import html
import asyncio
import urllib.parse
import base64
import feedparser
from dotenv import load_dotenv
from deep_translator import GoogleTranslator
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, ContextTypes, filters

load_dotenv()
TOKEN = os.getenv("BOT_TOKEN")

# Темы для взрослых (18+)
ADULT_TOPICS = {
    "🌍 Мир": "world news",
    "⚽ Спорт": "sport news",
    "🔬 Наука": "science news",
    "💼 Бизнес": "business news",
    "💻 IT": "technology news"
}

# Темы для детей (0-18)
KIDS_TOPICS = {
    "🧸 Игрушки": "toys news",
    "🍫 Сладости": "sweets candy news",
    "🎮 Игры": "video games news",
    "🎬 Мультфильмы": "cartoons animation news"
}

def get_topics_for_age(age_group: str) -> dict:
    """Возвращает словарь тем в зависимости от возрастной группы."""
    if age_group == "age_0_18":
        return KIDS_TOPICS
    return ADULT_TOPICS

MENU = ReplyKeyboardMarkup(
    [["🔄 Сменить сферу", "⚙️ Сменить возраст"], ["➕ Ещё новости", "ℹ️ Помощь"]],
    resize_keyboard=True
)

def age_buttons():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("👶 0-18 (Безопасный режим)", callback_data="age_0_18")],
        [InlineKeyboardButton("🔞 18+ (Без ограничений)", callback_data="age_18")]
    ])

def topic_buttons(age_group: str):
    topics = get_topics_for_age(age_group)
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(name, callback_data=name)]
        for name in topics
    ])

def clean_google_news_url(url: str) -> str:
    """Распаковывает редирект Google News в чистую ссылку на статью."""
    if "news.google.com/articles/" not in url:
        return url
    try:
        # 1. Убираем префикс и параметры запроса
        base64_part = url.split("articles/")[1].split("?")[0]
        # 2. Декодируем base64
        decoded = base64.b64decode(base64_part)
        # 3. Убираем служебные байты (обычно 4 в начале и 3 в конце)
        actual_url = decoded[4:-3].decode("utf-8", errors="ignore")
        return actual_url
    except Exception as e:
        print(f"⚠️ Не удалось распаковать ссылку {url}: {e}")
        return url

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Привет! Я Мистер Новостник 📰\nДля начала выбери свою возрастную группу:",
        reply_markup=age_buttons()
    )

async def news(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if "topic" not in context.user_data or "age" not in context.user_data:
        await context.bot.send_message(update.effective_chat.id, "Пожалуйста, начни заново с команды /start")
        return

    # ИСПРАВЛЕНИЕ: Берем английский поисковый запрос из словаря по русскому названию кнопки
    age_group = context.user_data["age"]
    topic_name = context.user_data["topic"]
    topics_dict = get_topics_for_age(age_group)
    raw_query = topics_dict.get(topic_name, "news") # Если вдруг не найдено, ищем просто "news"
    
    query = urllib.parse.quote_plus(raw_query)
    seen = context.user_data.setdefault("seen", set())

    safe_param = "&safe=active" if context.user_data["age"] == "age_0_18" else ""

    feeds = [
        (f"https://news.google.com/rss/search?q={query}&hl=ru&gl=RU&ceid=RU:ru{safe_param}", False),
        (f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en{safe_param}", True)
    ]

    articles = []
    for url, foreign in feeds:
        try:
            feed = await asyncio.to_thread(
                feedparser.parse, 
                url, 
                agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )
            for item in feed.entries:
                link = item.get("link", "")
                if link and link not in seen:
                    articles.append((item, link, foreign))
        except Exception as e:
            print(f"❌ Ошибка при чтении RSS ({url}): {e}")

    if not articles:
        await context.bot.send_message(
            update.effective_chat.id, 
            "Пока новых новостей нет (или произошла ошибка сети).", 
            reply_markup=MENU
        )
        return

    for item, link, foreign in articles[:5]:
        seen.add(link)
        title = item.get("title", "Новость")
        
        if foreign:
            try:
                translator = GoogleTranslator(source="auto", target="ru")
                title = await asyncio.to_thread(translator.translate, title)
            except Exception as e:
                print(f"❌ Ошибка перевода: {e}")

        # Очищаем ссылку от редиректов Google
        clean_link = clean_google_news_url(link)
        
        # Извлекаем домен источника для краткости
        try:
            source_domain = urllib.parse.urlparse(clean_link).netloc.replace("www.", "")
        except:
            source_domain = "Источник"

        # Форматируем сообщение: только заголовок, источник и короткая ссылка
        safe_title = html.escape(title)
        safe_source = html.escape(source_domain)
        safe_link = html.escape(clean_link, quote=True)
        
        text = (
            f"📰 <b>{safe_title}</b>\n\n"
            f"🔗 Источник: {safe_source}\n"
            f"<a href='{safe_link}'>Читать статью</a>"
        )
        
        try:
            await context.bot.send_message(
                update.effective_chat.id, text,
                parse_mode="HTML", reply_markup=MENU,
                disable_web_page_preview=True
            )
            await asyncio.sleep(0.5) 
        except Exception as e:
            print(f"❌ Ошибка отправки сообщения: {e}")

async def buttons(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    
    if q.data in ["age_0_18", "age_18"]:
        context.user_data["age"] = q.data
        age_text = "0-18 (Безопасный)" if q.data == "age_0_18" else "18+"
        # Показываем темы, соответствующие возрасту
        await q.message.reply_text(
            f"Возрастная группа: {age_text}\nТеперь выбери сферу новостей:",
            reply_markup=topic_buttons(q.data)
        )
    
    elif q.data in get_topics_for_age(context.user_data.get("age", "age_18")):
        context.user_data["topic"] = q.data
        context.user_data["seen"] = set()
        await q.message.reply_text("Выбрана сфера: " + q.data, reply_markup=MENU)
        await news(update, context)

async def messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    age_group = context.user_data.get("age", "age_18")
    
    if text == "🔄 Сменить сферу":
        if "age" in context.user_data:
            await update.message.reply_text("Выбери сферу:", reply_markup=topic_buttons(age_group))
        else:
            await update.message.reply_text("Сначала выбери возраст:", reply_markup=age_buttons())
            
    elif text == "⚙️ Сменить возраст":
        await update.message.reply_text("Выбери возрастную группу:", reply_markup=age_buttons())
        
    elif text == "➕ Ещё новости":
        if "topic" in context.user_data and "age" in context.user_data:
            await news(update, context)
        else:
            await update.message.reply_text("Сначала выбери возраст и сферу.", reply_markup=age_buttons())
            
    elif text == "ℹ️ Помощь":
        await update.message.reply_text("Выбирай возраст, сферу, получай новости и нажимай «Ещё новости».", reply_markup=MENU)

def main():
    if not TOKEN:
        print("Не найден токен! Проверь файл .env")
        return

    # Увеличиваем таймауты для стабильности
    app = Application.builder().token(TOKEN).read_timeout(30).connect_timeout(30).build()
    
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CallbackQueryHandler(buttons))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, messages))
    
    print("Мистер Новостник запущен!")
    app.run_polling()

if __name__ == "__main__":
    main()