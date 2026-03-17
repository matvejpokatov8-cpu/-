import sqlite3
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    ContextTypes,
    CallbackQueryHandler,
    ConversationHandler,
    MessageHandler,
    filters,
)
import telegram
import matplotlib.pyplot as plt
import io
import logging
import matplotlib

matplotlib.use('Agg')  # Для работы без графического интерфейса

# Настройка логирования
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

TOKEN = '8488692919:AAHoJdQfAsxnKONxWz_OTsbm-HVaYIEsu5w'
ADMIN_ID = 2123772472

# Состояния для ConversationHandler
CHECK_MOOD, CHECK_STRESS, TEMPERAMENT_TEST, FEEDBACK, WAITING_FOR_TIME = range(5)

# -------------------- DATABASE --------------------

conn = sqlite3.connect("school_helper.db", check_same_thread=False)
cursor = conn.cursor()

cursor.execute("""
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER UNIQUE,
    name TEXT,
    created_at TEXT,
    reminder_time TEXT DEFAULT '20:00',
    reminders_enabled INTEGER DEFAULT 1
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS mood_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    mood INTEGER,
    stress INTEGER,
    date TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS test_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    result TEXT,
    created_at TEXT
)
""")

cursor.execute("""
CREATE TABLE IF NOT EXISTS feedback (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    telegram_id INTEGER,
    text TEXT,
    created_at TEXT
)
""")

conn.commit()

# -------------------- MENU --------------------

def main_menu():
    keyboard = [
        [InlineKeyboardButton("ℹ О проекте", callback_data="about")],
        [InlineKeyboardButton("📊 Ежедневный чек-ин", callback_data="checkin")],
        [InlineKeyboardButton("📊 Моя статистика", callback_data="stats")],
        [InlineKeyboardButton("⏰ Настройки напоминаний", callback_data="reminder_settings")],
        [InlineKeyboardButton("📘 Психология простыми словами", callback_data="psycho_menu")],
        [InlineKeyboardButton("🧠 Пройти тест на темперамент", callback_data="test")],
        [InlineKeyboardButton("📚 Литература по психологии", callback_data="literature_menu")],
        [InlineKeyboardButton("🆘 Куда обращаться?", callback_data="help_menu")],
        [InlineKeyboardButton("📝 Оставить отзыв", callback_data="feedback")],
    ]
    return InlineKeyboardMarkup(keyboard)

def psychology_menu():
    keyboard = [
        [InlineKeyboardButton("Что такое стресс?", callback_data="psy_stress")],
        [InlineKeyboardButton("Что такое тревога?", callback_data="psy_anxiety")],
        [InlineKeyboardButton("Что такое выгорание?", callback_data="psy_burnout")],
        [InlineKeyboardButton("Как не выгорать в школе?", callback_data="psy_school")],
        [InlineKeyboardButton("Что такое темперамент?", callback_data="psy_temperament")],
        [InlineKeyboardButton("🧠 Тест на темперамент", callback_data="test")],
        [InlineKeyboardButton("📚 Литература", callback_data="literature_menu")],
        [InlineKeyboardButton("🆘 Куда обращаться?", callback_data="help_menu")],
        [InlineKeyboardButton("⬅ Назад", callback_data="back_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def literature_menu():
    keyboard = [
        [InlineKeyboardButton("📖 Книги", callback_data="lit_books")],
        [InlineKeyboardButton("📄 Статьи", callback_data="lit_articles")],
        [InlineKeyboardButton("🎥 Видеоуроки", callback_data="lit_videos")],
        [InlineKeyboardButton("📚 Вся подборка", callback_data="lit_all")],
        [InlineKeyboardButton("🆘 Куда обращаться?", callback_data="help_menu")],
        [InlineKeyboardButton("⬅ Назад", callback_data="back_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def help_menu():
    keyboard = [
        [InlineKeyboardButton("📞 Детский телефон доверия", callback_data="help_children")],
        [InlineKeyboardButton("👥 Психологическая помощь (район)", callback_data="help_psych")],
        [InlineKeyboardButton("🌐 Помощь рядом.рф", callback_data="help_online")],
        [InlineKeyboardButton("📋 Все контакты", callback_data="help_spb")],
        [InlineKeyboardButton("⬅ Назад", callback_data="back_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

def reminder_settings_menu():
    keyboard = [
        [InlineKeyboardButton("⏰ Установить время напоминания", callback_data="set_reminder_time")],
        [InlineKeyboardButton("🔔 Включить напоминания", callback_data="reminder_on")],
        [InlineKeyboardButton("🔕 Выключить напоминания", callback_data="reminder_off")],
        [InlineKeyboardButton("📊 Посмотреть статистику", callback_data="stats")],
        [InlineKeyboardButton("⬅ Назад в меню", callback_data="back_main")]
    ]
    return InlineKeyboardMarkup(keyboard)

# -------------------- START --------------------

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user

    cursor.execute(
        "INSERT OR IGNORE INTO users (telegram_id, name, created_at) VALUES (?, ?, ?)",
        (user.id, user.first_name, datetime.now().isoformat())
    )
    conn.commit()

    # Проверяем, есть ли у пользователя напоминания
    cursor.execute("SELECT reminders_enabled, reminder_time FROM users WHERE telegram_id = ?", (user.id,))
    user_data = cursor.fetchone()
    
    if user_data and user_data[0] == 1 and context.application.job_queue:
        # Если напоминания включены и job_queue доступен, планируем их
        schedule_daily_reminder(context.application.job_queue, user.id, user_data[1])

    await update.message.reply_text(
        f"Привет, {user.first_name} 👋\n\n"
        "📚 Добро пожаловать в School Helper!\n\n"
        "Бот поможет понять себя, управлять стрессом и определить темперамент.\n"
        "Теперь с ежедневными напоминаниями и графиками твоего настроения!\n\n"
        "Выбери действие:",
        reply_markup=main_menu()
    )

# -------------------- REMINDERS --------------------

async def reminder_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    cursor.execute("SELECT reminders_enabled, reminder_time FROM users WHERE telegram_id = ?", (user_id,))
    user_data = cursor.fetchone()
    
    status = "🔔 Включены" if user_data[0] == 1 else "🔕 Выключены"
    time = user_data[1] if user_data[1] else "20:00"
    
    text = (
        f"⏰ **Настройки напоминаний**\n\n"
        f"Статус: {status}\n"
        f"Время: {time}\n\n"
        f"Что ты хочешь изменить?"
    )
    
    await safe_edit_message(query, text, reminder_settings_menu())

async def set_reminder_time_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    await safe_edit_message(
        query,
        "⏰ Напиши время для ежедневного напоминания в формате ЧЧ:ММ (например, 20:00)\n\n"
        "Или нажми /cancel для отмены",
        None
    )
    return WAITING_FOR_TIME

async def set_reminder_time_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    time_text = update.message.text
    
    try:
        # Проверяем формат времени
        hours, minutes = map(int, time_text.split(':'))
        if 0 <= hours <= 23 and 0 <= minutes <= 59:
            time_str = f"{hours:02d}:{minutes:02d}"
            
            # Сохраняем в БД
            cursor.execute(
                "UPDATE users SET reminder_time = ? WHERE telegram_id = ?",
                (time_str, user.id)
            )
            conn.commit()
            
            # Обновляем задачу в планировщике
            if context.application.job_queue:
                update_daily_reminder(context.application.job_queue, user.id, time_str)
            
            await update.message.reply_text(
                f"✅ Время напоминания установлено на {time_str}",
                reply_markup=main_menu()
            )
        else:
            await update.message.reply_text(
                "❌ Неправильный формат. Используй ЧЧ:ММ (например, 20:00)",
                reply_markup=main_menu()
            )
    except:
        await update.message.reply_text(
            "❌ Неправильный формат. Используй ЧЧ:ММ (например, 20:00)",
            reply_markup=main_menu()
        )
    
    return ConversationHandler.END

async def reminder_on(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    cursor.execute("UPDATE users SET reminders_enabled = 1 WHERE telegram_id = ?", (user_id,))
    cursor.execute("SELECT reminder_time FROM users WHERE telegram_id = ?", (user_id,))
    reminder_time = cursor.fetchone()[0]
    conn.commit()
    
    # Планируем напоминание
    if context.application.job_queue:
        schedule_daily_reminder(context.application.job_queue, user_id, reminder_time)
    
    await safe_edit_message(
        query,
        f"🔔 Напоминания включены! Теперь я буду напоминать тебе о чек-ине каждый день в {reminder_time}",
        main_menu()
    )

async def reminder_off(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    cursor.execute("UPDATE users SET reminders_enabled = 0 WHERE telegram_id = ?", (user_id,))
    conn.commit()
    
    # Удаляем задачу из планировщика
    if context.application.job_queue:
        remove_daily_reminder(context.application.job_queue, user_id)
    
    await safe_edit_message(
        query,
        "🔕 Напоминания выключены",
        main_menu()
    )

def schedule_daily_reminder(job_queue, user_id, reminder_time):
    """Планирует ежедневное напоминание для пользователя"""
    if not reminder_time:
        reminder_time = "20:00"
    
    try:
        hours, minutes = map(int, reminder_time.split(':'))
        
        # Создаем время для запуска
        now = datetime.now()
        first_run = now.replace(hour=hours, minute=minutes, second=0, microsecond=0)
        
        # Если время уже прошло сегодня, планируем на завтра
        if first_run < now:
            first_run += timedelta(days=1)
        
        # Планируем повторение каждый день
        job_queue.run_daily(
            send_reminder,
            time=first_run.time(),
            days=tuple(range(7)),  # Все дни недели
            data=user_id,
            name=f"reminder_{user_id}"
        )
    except Exception as e:
        logger.error(f"Ошибка при планировании напоминания для {user_id}: {e}")

def update_daily_reminder(job_queue, user_id, new_time):
    """Обновляет время напоминания"""
    remove_daily_reminder(job_queue, user_id)
    schedule_daily_reminder(job_queue, user_id, new_time)

def remove_daily_reminder(job_queue, user_id):
    """Удаляет напоминание для пользователя"""
    try:
        current_jobs = job_queue.get_jobs_by_name(f"reminder_{user_id}")
        for job in current_jobs:
            job.schedule_removal()
    except Exception as e:
        logger.error(f"Ошибка при удалении напоминания для {user_id}: {e}")

async def send_reminder(context: ContextTypes.DEFAULT_TYPE):
    """Отправляет напоминание о чек-ине"""
    job = context.job
    user_id = job.data
    
    # Проверяем, включены ли еще напоминания
    cursor.execute("SELECT reminders_enabled FROM users WHERE telegram_id = ?", (user_id,))
    result = cursor.fetchone()
    
    if result and result[0] == 1:
        try:
            keyboard = [[InlineKeyboardButton("📊 Пройти чек-ин", callback_data="checkin")]]
            await context.bot.send_message(
                chat_id=user_id,
                text="🔔 Привет! Не забудь отметить свое настроение и уровень стресса сегодня!",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
        except Exception as e:
            logger.error(f"Не удалось отправить напоминание пользователю {user_id}: {e}")

# -------------------- STATISTICS --------------------

async def show_statistics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    user_id = query.from_user.id
    
    # Получаем данные за последние 30 дней
    cursor.execute("""
        SELECT date, mood, stress FROM mood_logs 
        WHERE telegram_id = ? 
        ORDER BY date DESC LIMIT 30
    """, (user_id,))
    
    logs = cursor.fetchall()
    
    if not logs:
        # Отправляем новое сообщение вместо редактирования
        await context.bot.send_message(
            chat_id=user_id,
            text="📊 У тебя пока нет данных для статистики.\n\nПройди чек-ин несколько раз, чтобы увидеть графики своего настроения!",
            reply_markup=main_menu()
        )
        # Подтверждаем callback, но не редактируем старое сообщение
        return
    
    try:
        # Создаем график
        dates = []
        moods = []
        stresses = []
        
        for log in reversed(logs):  # Переворачиваем для хронологического порядка
            date_str = log[0][:10]  # Берем только дату
            dates.append(date_str[-5:])  # Последние 5 символов (ДД-ММ)
            moods.append(log[1])
            stresses.append(log[2])
        
        # Создаем график
        plt.figure(figsize=(12, 6))
        
        # График настроения
        plt.subplot(1, 2, 1)
        plt.plot(dates, moods, 'b-o', linewidth=2, markersize=6, label='Настроение')
        plt.fill_between(dates, moods, alpha=0.3, color='blue')
        plt.ylim(0, 11)
        plt.ylabel('Уровень (1-10)')
        plt.title('📈 Динамика настроения')
        plt.xticks(rotation=45, ha='right')
        plt.grid(True, alpha=0.3)
        plt.legend()
        
        # График стресса
        plt.subplot(1, 2, 2)
        plt.plot(dates, stresses, 'r-o', linewidth=2, markersize=6, label='Стресс', color='red')
        plt.fill_between(dates, stresses, alpha=0.3, color='red')
        plt.ylim(0, 11)
        plt.ylabel('Уровень (1-10)')
        plt.title('📉 Динамика стресса')
        plt.xticks(rotation=45, ha='right')
        plt.grid(True, alpha=0.3)
        plt.legend()
        
        plt.tight_layout()
        
        # Сохраняем график в байты
        buf = io.BytesIO()
        plt.savefig(buf, format='png', dpi=100)
        buf.seek(0)
        plt.close()
        
        # Считаем статистику
        avg_mood = sum(moods) / len(moods)
        avg_stress = sum(stresses) / len(stresses)
        last_mood = moods[-1]
        last_stress = stresses[-1]
        
        # Тренды
        if len(moods) >= 7:
            recent_mood = sum(moods[-7:]) / 7
            recent_stress = sum(stresses[-7:]) / 7
            mood_trend = "📈 растет" if recent_mood > avg_mood else "📉 падает" if recent_mood < avg_mood else "➡ стабилен"
            stress_trend = "📈 растет" if recent_stress > avg_stress else "📉 падает" if recent_stress < avg_stress else "➡ стабилен"
        else:
            mood_trend = "недостаточно данных"
            stress_trend = "недостаточно данных"
        
        stats_text = (
            f"📊 **Твоя статистика за {len(logs)} дней**\n\n"
            f"**Последний чек-ин:**\n"
            f"• Настроение: {last_mood}/10\n"
            f"• Стресс: {last_stress}/10\n\n"
            f"**Средние значения:**\n"
            f"• Настроение: {avg_mood:.1f}/10\n"
            f"• Стресс: {avg_stress:.1f}/10\n\n"
            f"**Тренды за неделю:**\n"
            f"• Настроение: {mood_trend}\n"
            f"• Стресс: {stress_trend}\n\n"
            f"Совет: {'🌟 Отличное настроение!' if avg_mood > 7 else '💪 Держись, всё наладится!' if avg_mood < 4 else '✨ Всё в пределах нормы!'}"
        )
        
        # ИСПРАВЛЕНО: Отправляем всё новыми сообщениями, не трогаем старое
        await context.bot.send_photo(
            chat_id=user_id,
            photo=buf,
            caption=stats_text,
            reply_markup=main_menu()
        )
        
        # Просто отвечаем на callback, не редактируя сообщение
        await query.answer("📊 График отправлен!")
        
    except Exception as e:
        logger.error(f"Ошибка при создании статистики: {e}")
        await context.bot.send_message(
            chat_id=user_id,
            text="📊 Произошла ошибка при создании графика. Попробуй позже.",
            reply_markup=main_menu()
        )

# -------------------- PSYCHOLOGY --------------------

async def safe_edit_message(query, text, reply_markup=None):
    """Безопасное редактирование сообщения с обработкой ошибок"""
    try:
        await query.edit_message_text(
            text=text,
            reply_markup=reply_markup,
            parse_mode='Markdown'
        )
    except telegram.error.BadRequest as e:
        if "Message is not modified" in str(e):
            await query.answer()
        elif "Message to edit not found" in str(e) or "There is no text in the message to edit" in str(e):
            # Если сообщение не найдено или не содержит текст, отправляем новое
            await query.message.reply_text(
                text=text,
                reply_markup=reply_markup,
                parse_mode='Markdown'
            )
        else:
            logger.error(f"Ошибка при редактировании сообщения: {e}")
            await query.answer()

async def psychology_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для раздела психологии"""
    query = update.callback_query
    await query.answer()
    
    logger.info(f"Psychology handler: {query.data}")

    texts = {
        "psycho_menu": (
            "📘 Психология простыми словами\n\n"
            "Здесь ты можешь разобраться, как работает психика "
            "и как это связано со школой, экзаменами и нагрузкой.\n\n"
            "Выбери тему:"
        ),
        "psy_stress": (
            "📌 Почему возникает стресс и как он работает?\n\n"
            "Стресс — это естественная реакция организма на нагрузку или угрозу.\n\n"
            "Когда ты переживаешь перед контрольной или сдачей проекта, "
            "мозг воспринимает это как вызов и включает режим мобилизации.\n\n"
            "🔬 Что происходит в организме:\n"
            "• повышается пульс\n"
            "• ускоряется дыхание\n"
            "• усиливается концентрация\n\n"
            "⚡ Краткосрочный стресс полезен — он помогает собраться.\n"
            "⛔ Хронический стресс истощает нервную систему.\n\n"
            "📚 В школе стресс чаще всего вызывают:\n"
            "• давление оценок\n"
            "• перегрузка домашними заданиями\n"
            "• страх не оправдать ожидания\n\n"
            "✔ Что помогает снизить стресс:\n"
            "• планировать подготовку заранее\n"
            "• разбивать задачи на маленькие шаги\n"
            "• делать паузы каждые 45–60 минут\n"
            "• соблюдать режим сна"
        ),
        "psy_anxiety": (
            "📌 Почему появляется тревога и как её снизить?\n\n"
            "Тревога — это ощущение внутреннего беспокойства "
            "в ожидании возможной угрозы.\n\n"
            "Она часто возникает перед:\n"
            "• экзаменами\n"
            "• выступлениями\n"
            "• важными разговорами\n\n"
            "💭 Главное отличие тревоги от страха:\n"
            "Страх — это реакция на реальную опасность.\n"
            "Тревога — на возможную.\n\n"
            "🔎 Признаки тревоги:\n"
            "• навязчивые мысли\n"
            "• напряжение в теле\n"
            "• учащённое сердцебиение\n\n"
            "✔ Практики для школы:\n"
            "1. Дыхание 4–4–6 (вдох 4 сек, пауза 4, выдох 6)\n"
            "2. Выписать пугающие мысли и проверить их на реалистичность\n"
            "3. Подготовиться заранее — это снижает неопределённость\n"
            "4. Сфокусироваться на процессе, а не на оценке"
        ),
        "psy_burnout": (
            "📌 Как понять, что начинается выгорание?\n\n"
            "Выгорание — это состояние эмоционального и физического истощения "
            "из-за длительного стресса.\n\n"
            "📉 Признаки:\n"
            "• усталость даже после отдыха\n"
            "• отсутствие мотивации\n"
            "• раздражительность\n"
            "• ощущение «всё бессмысленно»\n\n"
            "В школе выгорание часто появляется, "
            "когда ученик долго работает без полноценного восстановления.\n\n"
            "⚠ Основная ошибка — игнорировать первые признаки.\n\n"
            "✔ Что важно делать:\n"
            "• чередовать нагрузку и отдых\n"
            "• оставлять время на хобби\n"
            "• не стремиться к идеалу во всём\n"
            "• обсуждать сложные моменты с близкими"
        ),
        "psy_school": (
            "📚 Как не выгорать в школе?\n\n"
            "1️⃣ Планируй неделю заранее.\n"
            "Когда есть план, тревога снижается.\n\n"
            "2️⃣ Работай по принципу 45/10.\n"
            "45 минут учёбы — 10 минут перерыва.\n\n"
            "3️⃣ Не учись по 5–6 часов подряд.\n"
            "Мозг теряет эффективность.\n\n"
            "4️⃣ Имей минимум одно занятие «для себя».\n"
            "Спорт, музыка, прогулки — это не трата времени, а восстановление.\n\n"
            "5️⃣ Не сравнивай себя с отличниками.\n"
            "Сравнивай себя сегодняшнего с собой вчерашним.\n\n"
            "6️⃣ Сон важнее дополнительного часа подготовки."
        ),
        "psy_temperament": (
            "📌 Что такое темперамент и какие бывают типы?\n\n"
            "Темперамент — это врождённый стиль поведения и реакции на мир.\n\n"
            "Он влияет на:\n"
            "• скорость реакции\n"
            "• эмоциональность\n"
            "• устойчивость к стрессу\n"
            "• уровень активности\n\n"
            "🟡 Сангвиник\n"
            "Активный, общительный, легко адаптируется.\n"
            "В школе быстро включается в работу, "
            "но может терять интерес.\n\n"
            "🔴 Холерик\n"
            "Энергичный, решительный, лидер.\n"
            "Быстро принимает решения, "
            "но может быть импульсивным.\n\n"
            "🟢 Флегматик\n"
            "Спокойный, устойчивый, надёжный.\n"
            "Работает медленно, но качественно.\n"
            "Хорошо переносит рутину.\n\n"
            "🔵 Меланхолик\n"
            "Чувствительный, глубокий, аналитичный.\n"
            "Сильно переживает неудачи, "
            "но внимателен к деталям.\n\n"
            "💡 Важно: большинство людей — смешанные типы."
        )
    }

    if query.data == "psycho_menu":
        await safe_edit_message(query, texts["psycho_menu"], psychology_menu())
    elif query.data in texts:
        await safe_edit_message(query, texts[query.data], psychology_menu())
    elif query.data == "back_main":
        await safe_edit_message(query, "Главное меню:", main_menu())

# -------------------- LITERATURE --------------------

async def literature_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для раздела литературы по психологии"""
    query = update.callback_query
    await query.answer()
    
    logger.info(f"Literature handler: {query.data}")

    literature_texts = {
        "literature_menu": (
            "📚 **Литература по психологии**\n\n"
            "Здесь собраны лучшие книги, статьи и видеоуроки по психологии "
            "на русском языке. Выбери категорию:"
        ),
        "lit_books": (
            "📖 **Книги по психологии**\n\n"
            "**Современные бестселлеры:**\n\n"
            "1. **«К себе нежно»** — Ольга Примаченко\n"
            "   О бережном отношении к себе, принятии чувств и личных границах.\n\n"
            "2. **«Я не верю себе»** — Екатерина Хломова\n"
            "   Как перестать быть заложником обстоятельств и научиться делать выбор.\n\n"
            "3. **«Страдаю, но остаюсь»** — Полина Гавердовская\n"
            "   О созависимых отношениях и дисфункциональных семьях.\n\n"
            "4. **«Чертовы подростки!»** — Никита Карпов\n"
            "   Для родителей, которые хотят понимать своих детей.\n\n"
            "5. **«Все дело в роду»** — Инна Хамитова\n"
            "   Как семейные сценарии влияют на нашу жизнь.\n\n"
            "**Мировая классика:**\n\n"
            "6. **«В поисках потока»** — Михай Чиксентмихайи\n"
            "   О состоянии полной поглощенности делом.\n\n"
            "7. **«Свобода от тревоги»** — Роберт Лихи\n"
            "   Практическое руководство по борьбе с тревогой.\n\n"
            "8. **«12 правил жизни»** — Джордан Питерсон\n"
            "   О порядке, смысле и ответственности.\n\n"
            "9. **«7 навыков высокоэффективных людей»** — Стивен Кови\n"
            "   Как выстраивать осознанную жизнь.\n\n"
            "10. **«Как перестать беспокоиться и начать жить»** — Дейл Карнеги\n"
            "    Проверенный практикум по обретению душевного равновесия."
        ),
        "lit_articles": (
            "📄 **Интересные статьи по психологии**\n\n"
            "**Портал PsyJournals.ru** — научные и практические статьи:\n\n"
            "**Популярные темы 2025:**\n\n"
            "1. **Травма и психотерапия**\n"
            "   Статьи о комплексном ПТСР и методе EMDR.\n\n"
            "2. **Диагностика**\n"
            "   Адаптация опросников: школьная тревожность, стресс, эмоциональный интеллект.\n\n"
            "3. **Детская и образовательная психология**\n"
            "   Психологическая безопасность в школе, трудности в обучении.\n\n"
            "4. **Стандартизация теста школьной тревожности Филлипса**\n"
            "   Актуальные исследования 2025 года.\n\n"
            "5. **Психотерапия последствий продолжительной травматизации**\n"
            "   Современные методы помощи."
        ),
        "lit_videos": (
            "🎥 **Видеоуроки и лекции по психологии**\n\n"
            "1. **Курс лекций «Общая психология» В.В. Петухова**\n"
            "   Классический курс на RUTUBE (более 40 видео).\n"
            "   Темы: психология сознания, поведения, личности, эмоций, воли.\n"
            "   Глубокое и структурированное понимание предмета.\n\n"
            "2. **Канал психофизиолога Юрия Щербатых**\n"
            "   Короткие практичные видео:\n"
            "   • Психология стресса\n"
            "   • Тайм-менеджмент\n"
            "   • Тренинги в организации\n"
            "   • Прикладные темы доступным языком"
        ),
        "lit_all": (
            "📚 **Вся подборка материалов**\n\n"
            "**КНИГИ:**\n"
            "• «К себе нежно» — Ольга Примаченко\n"
            "• «Я не верю себе» — Екатерина Хломова\n"
            "• «Страдаю, но остаюсь» — Полина Гавердовская\n"
            "• «Чертовы подростки!» — Никита Карпов\n"
            "• «Все дело в роду» — Инна Хамитова\n"
            "• «В поисках потока» — Михай Чиксентмихайи\n"
            "• «Свобода от тревоги» — Роберт Лихи\n"
            "• «12 правил жизни» — Джордан Питерсон\n"
            "• «7 навыков высокоэффективных людей» — Стивен Кови\n"
            "• «Как перестать беспокоиться...» — Дейл Карнеги\n\n"
            "**СТАТЬИ:**\n"
            "• PsyJournals.ru — научные публикации\n"
            "• Травма и психотерапия (ПТСР, EMDR)\n"
            "• Диагностика тревожности и стресса\n"
            "• Детская психология и безопасность в школе\n\n"
            "**ВИДЕО:**\n"
            "• Курс В.В. Петухова (RUTUBE)\n"
            "• Канал Юрия Щербатых (практическая психология)"
        )
    }

    if query.data == "literature_menu":
        await safe_edit_message(query, literature_texts["literature_menu"], literature_menu())
    elif query.data in literature_texts:
        # Добавляем кнопку "Назад" к тексту
        keyboard = [[InlineKeyboardButton("⬅ Назад к литературе", callback_data="literature_menu")]]
        await safe_edit_message(
            query, 
            literature_texts[query.data], 
            InlineKeyboardMarkup(keyboard)
        )
    elif query.data == "back_main":
        await safe_edit_message(query, "Главное меню:", main_menu())

# -------------------- HELP SECTION --------------------

async def help_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Обработчик для раздела помощи и телефонов доверия"""
    query = update.callback_query
    await query.answer()
    
    logger.info(f"Help handler: {query.data}")

    help_texts = {
        "help_menu": (
            "🆘 **Куда обратиться за помощью?**\n\n"
            "Детский телефон доверия **8 800 2000 122**\n\n"
            "Центр социальной помощи семье и детям Петроградского района\n"
            "**573 98-22**\n\n"
            "Школьный психолог (каб. 27) – Полунина Ольга Викторовна\n"
            "**233 76 65**\n\n"
            "Онлайн ресурс для подростков «Помощь рядом.рф» с 11 до 23 часов\n"
            "**https://pomoschryadom.ru/**"
        ),
        "help_children": (
            "📞 **Детский телефон доверия**\n\n"
            "**8 800 2000 122**\n\n"
            "📌 Единый общероссийский телефон доверия для детей, подростков и их родителей.\n\n"
            "✨ **Особенности:**\n"
            "• Бесплатно\n"
            "• Анонимно\n"
            "• Круглосуточно\n"
            "• Профессиональная психологическая помощь\n\n"
            "Ты можешь позвонить и рассказать о том, что тебя беспокоит: "
            "проблемы в школе, с друзьями, в семье, личные переживания."
        ),
        "help_psych": (
            "👥 **Психологическая помощь**\n\n"
            "**Центр социальной помощи семье и детям Петроградского района**\n"
            "**573 98-22**\n\n"
            "**Школьный психолог (каб. 27) – Полунина Ольга Викторовна**\n"
            "**233 76 65**\n\n"
            "📍 Обращайся за поддержкой к специалистам, которые всегда готовы помочь!"
        ),
        "help_online": (
            "🌐 **Онлайн-ресурсы для поддержки**\n\n"
            "**Онлайн ресурс для подростков «Помощь рядом.рф»**\n"
            "⏰ **Часы работы: с 11 до 23 часов**\n\n"
            "**Сайт:**\n"
            "**https://pomoschryadom.ru/**\n\n"
            "На сайте ты можешь:\n"
            "• Получить бесплатную психологическую помощь онлайн\n"
            "• Пообщаться с психологом в чате\n"
            "• Найти полезные статьи и советы\n"
            "• Задать вопросы анонимно"
        ),
        "help_spb": (
            "🏥 **Куда обратиться?**\n\n"
            "**Детский телефон доверия**\n"
            "8 800 2000 122\n\n"
            "**Центр социальной помощи семье и детям Петроградского района**\n"
            "573 98-22\n\n"
            "**Школьный психолог (каб. 27) – Полунина Ольга Викторовна**\n"
            "233 76 65\n\n"
            "**Онлайн ресурс для подростков «Помощь рядом.рф»**\n"
            "с 11 до 23 часов\n"
            "https://pomoschryadom.ru/"
        )
    }

    if query.data == "help_menu":
        # В главном меню помощи показываем все контакты сразу
        help_menu_text = (
            "🆘 **Куда обратиться?**\n\n"
            "Детский телефон доверия **8 800 2000 122**\n\n"
            "Центр социальной помощи семье и детям Петроградского района\n"
            "**573 98-22**\n\n"
            "Школьный психолог (каб. 27) – Полунина Ольга Викторовна\n"
            "**233 76 65**\n\n"
            "Онлайн ресурс для подростков «Помощь рядом.рф» с 11 до 23 часов\n"
            "**https://pomoschryadom.ru/**"
        )
        await safe_edit_message(query, help_menu_text, help_menu())
    elif query.data in help_texts:
        # Для конкретных разделов показываем детальную информацию
        keyboard = [[InlineKeyboardButton("⬅ Назад к помощи", callback_data="help_menu")]]
        await safe_edit_message(
            query, 
            help_texts[query.data], 
            InlineKeyboardMarkup(keyboard)
        )
    elif query.data == "back_main":
        await safe_edit_message(query, "Главное меню:", main_menu())

# -------------------- CHECK-IN --------------------

async def start_checkin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    # Проверяем, проходил ли пользователь чек-ин сегодня
    today = datetime.now().date().isoformat()
    cursor.execute(
        "SELECT COUNT(*) FROM mood_logs WHERE telegram_id = ? AND date LIKE ?",
        (query.from_user.id, f"{today}%")
    )
    count = cursor.fetchone()[0]
    
    if count > 0:
        keyboard = [
            [InlineKeyboardButton("✅ Всё равно пройти", callback_data="force_checkin")],
            [InlineKeyboardButton("📊 Посмотреть статистику", callback_data="stats")],
            [InlineKeyboardButton("🆘 Куда обращаться?", callback_data="help_menu")],
            [InlineKeyboardButton("⬅ Назад", callback_data="back_main")]
        ]
        await safe_edit_message(
            query,
            "⚠️ Ты уже проходил чек-ин сегодня!\n\n"
            "Хочешь пройти еще раз или посмотреть статистику?",
            InlineKeyboardMarkup(keyboard)
        )
        return CHECK_MOOD
    
    keyboard = [[InlineKeyboardButton(str(i), callback_data=f"mood_{i}")] for i in range(1, 11)]
    await safe_edit_message(query, "Оцени настроение (1–10):", InlineKeyboardMarkup(keyboard))
    return CHECK_MOOD

async def force_checkin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    
    keyboard = [[InlineKeyboardButton(str(i), callback_data=f"mood_{i}")] for i in range(1, 11)]
    await safe_edit_message(query, "Оцени настроение (1–10):", InlineKeyboardMarkup(keyboard))
    return CHECK_MOOD

async def save_mood(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["mood"] = int(query.data.split("_")[1])

    keyboard = [[InlineKeyboardButton(str(i), callback_data=f"stress_{i}")] for i in range(1, 11)]
    await safe_edit_message(query, "Оцени стресс (1–10):", InlineKeyboardMarkup(keyboard))
    return CHECK_STRESS

async def save_stress(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    mood = context.user_data["mood"]
    stress = int(query.data.split("_")[1])

    cursor.execute(
        "INSERT INTO mood_logs (telegram_id, mood, stress, date) VALUES (?, ?, ?, ?)",
        (query.from_user.id, mood, stress, datetime.now().isoformat())
    )
    conn.commit()

    # Анализ результатов
    analysis = ""
    if mood >= 8 and stress <= 3:
        analysis = "🌟 Отличный день! Ты полон энергии и спокоен."
    elif mood <= 3 and stress >= 8:
        analysis = "💪 Похоже, сегодня трудный день. Помни, что можно отдохнуть и выдохнуть."
    elif mood - stress >= 5:
        analysis = "😊 Настроение отличное, несмотря на стресс! Ты справляешься."
    elif stress - mood >= 5:
        analysis = "🌊 Стресс высоковат. Попробуй сделать паузу и подышать."
    else:
        analysis = "✨ Всё в пределах нормы. Хорошего дня!"

    # Добавляем кнопку помощи в результаты чек-ина
    keyboard = [
        [
            InlineKeyboardButton("📊 Моя статистика", callback_data="stats"),
            InlineKeyboardButton("🆘 Куда обращаться?", callback_data="help_menu")
        ],
        [InlineKeyboardButton("⬅ В меню", callback_data="back_main")]
    ]
    
    await safe_edit_message(
        query, 
        f"✅ Чек-ин сохранен!\n\n{analysis}\n\nХочешь посмотреть статистику или нужна помощь?", 
        InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END

# -------------------- TEMPERAMENT TEST --------------------

temperament_questions = [
    ("Мне легко знакомиться с новыми людьми.", "sanguine"),
    ("Я часто действую импульсивно.", "choleric"),
    ("Я редко проявляю сильные эмоции.", "phlegmatic"),
    ("Я глубоко переживаю неудачи.", "melancholic"),
    ("Мне нравится быть в центре внимания.", "sanguine"),
    ("Я быстро раздражаюсь.", "choleric"),
    ("Я предпочитаю стабильность.", "phlegmatic"),
    ("Я склонен к самоанализу.", "melancholic"),
    ("Я энергичен большую часть времени.", "sanguine"),
    ("Я люблю конкуренцию.", "choleric"),
    ("Мне комфортен спокойный ритм.", "phlegmatic"),
    ("Я чувствителен к критике.", "melancholic"),
    ("Я быстро адаптируюсь.", "sanguine"),
    ("Я могу резко отстаивать мнение.", "choleric"),
    ("Я сохраняю спокойствие в конфликте.", "phlegmatic"),
    ("Я часто тревожусь.", "melancholic"),
    ("Я быстро принимаю решения.", "sanguine"),
    ("Я настойчив в достижении целей.", "choleric"),
    ("Мне важно всё обдумать заранее.", "phlegmatic"),
    ("Я глубоко анализирую свои эмоции.", "melancholic"),
]

temperament_traits = {
    "sanguine": "🟡 Сангвиник — общительный, энергичный, быстро адаптируется.",
    "choleric": "🔴 Холерик — решительный, эмоциональный лидер.",
    "phlegmatic": "🟢 Флегматик — спокойный, устойчивый, надежный.",
    "melancholic": "🔵 Меланхолик — чувствительный, глубокий аналитик."
}

async def start_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    context.user_data["index"] = 0
    context.user_data["scores"] = {
        "sanguine": 0,
        "choleric": 0,
        "phlegmatic": 0,
        "melancholic": 0,
    }

    return await ask_question(query, context)

async def ask_question(query, context):
    index = context.user_data["index"]
    question = temperament_questions[index][0]

    keyboard = [
        [InlineKeyboardButton("Совершенно не согласен", callback_data="0")],
        [InlineKeyboardButton("Скорее не согласен", callback_data="1")],
        [InlineKeyboardButton("Скорее согласен", callback_data="2")],
        [InlineKeyboardButton("Полностью согласен", callback_data="3")],
    ]

    await safe_edit_message(
        query, 
        f"Вопрос {index+1}/20\n\n{question}",
        InlineKeyboardMarkup(keyboard)
    )
    return TEMPERAMENT_TEST

async def handle_test(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    score = int(query.data)
    index = context.user_data["index"]
    t_type = temperament_questions[index][1]

    context.user_data["scores"][t_type] += score
    context.user_data["index"] += 1

    if context.user_data["index"] < 20:
        return await ask_question(query, context)

    scores = context.user_data["scores"]
    sorted_scores = sorted(scores.items(), key=lambda x: x[1], reverse=True)

    primary, p_score = sorted_scores[0]
    secondary, s_score = sorted_scores[1]

    if abs(p_score - s_score) <= 3:
        result = f"Смешанный тип:\n\n{temperament_traits[primary]}\n\n+ {temperament_traits[secondary]}"
    else:
        result = f"Ваш темперамент:\n\n{temperament_traits[primary]}"

    # Сохраняем результат в БД
    cursor.execute(
        "INSERT INTO test_results (telegram_id, result, created_at) VALUES (?, ?, ?)",
        (query.from_user.id, result, datetime.now().isoformat())
    )
    conn.commit()

    await safe_edit_message(query, result, main_menu())
    return ConversationHandler.END

# -------------------- FEEDBACK --------------------

async def start_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await safe_edit_message(query, "Напишите отзыв одним сообщением.\nДля отмены — /cancel", None)
    return FEEDBACK

async def save_feedback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = update.message.text

    cursor.execute(
        "INSERT INTO feedback (telegram_id, text, created_at) VALUES (?, ?, ?)",
        (user.id, text, datetime.now().isoformat())
    )
    conn.commit()

    await context.bot.send_message(
        chat_id=ADMIN_ID,
        text=f"📩 Новый отзыв\n\n👤 {user.first_name} (ID: {user.id})\n\n{text}"
    )

    await update.message.reply_text("Спасибо! Отзыв отправлен.", reply_markup=main_menu())
    return ConversationHandler.END

async def view_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        await update.message.reply_text("У вас нет прав для просмотра отзывов.")
        return

    cursor.execute("SELECT telegram_id, text, created_at FROM feedback ORDER BY id DESC LIMIT 10")
    rows = cursor.fetchall()

    if not rows:
        await update.message.reply_text("Пока нет отзывов.")
        return

    for row in rows:
        await update.message.reply_text(
            f"👤 ID: {row[0]}\n🕒 {row[2]}\n\n{row[1]}"
        )

# -------------------- MENU HANDLER --------------------

async def menu_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Основной обработчик для меню"""
    query = update.callback_query
    await query.answer()
    
    logger.info(f"Menu handler: {query.data}")

    if query.data == "stats":
        await show_statistics(update, context)
    elif query.data == "reminder_settings":
        await reminder_settings(update, context)
    elif query.data == "reminder_on":
        await reminder_on(update, context)
    elif query.data == "reminder_off":
        await reminder_off(update, context)
    elif query.data == "about":
        about_text = (
            "🌟 **О проекте School Helper** 🌟\n\n"
            "**School Helper** — это твой персональный помощник для поддержки "
            "психического здоровья и эмоционального благополучия в школе.\n\n"
            
            "🎯 **Наша миссия**\n"
            "Помочь школьникам лучше понимать себя, справляться со стрессом "
            "и сохранять баланс между учебой и жизнью.\n\n"
            
            "📚 **Что ты найдешь в боте:**\n"
            "• **Ежедневный чек-ин** — отслеживай свое настроение и уровень стресса\n"
            "• **Психология простыми словами** — понятные объяснения сложных тем\n"
            "• **Тест на темперамент** — узнай особенности своей личности\n"
            "• **Литература по психологии** — подборка книг, статей и видео\n"
            "• **Куда обращаться?** — телефоны доверия и ресурсы помощи\n"
            "• **Статистика и графики** — визуализация твоего эмоционального состояния\n"
            "• **Напоминания** — бот будет напоминать о чек-ине каждый день\n"
            "• **Возможность оставить отзыв** — помоги нам стать лучше\n\n"
            
            "🧠 **Почему это важно?**\n"
            "Современная школа — это большие нагрузки, стресс и давление. "
            "Мы хотим, чтобы каждый ученик чувствовал поддержку и знал, "
            "как заботиться о своем ментальном здоровье.\n\n"
            
            "🔒 **Конфиденциальность**\n"
            "Все данные хранятся анонимно и используются только для улучшения "
            "работы бота. Твои ответы на чек-ин видны только тебе.\n\n"
            
            "📌 **Версия бота:** 2.3\n"
            "📅 **Дата создания:** 2024\n"
            "✨ **Новые функции:** Раздел помощи с контактами Санкт-Петербурга\n\n"
            
            "💡 *Заботься о себе и помни: твое ментальное здоровье — в приоритете!*"
        )
        
        about_keyboard = [
            [InlineKeyboardButton("⭐ Поддержать проект", callback_data="support")],
            [InlineKeyboardButton("⬅ Назад в меню", callback_data="back_main")]
        ]
        
        await safe_edit_message(
            query, 
            about_text,
            InlineKeyboardMarkup(about_keyboard)
        )
    elif query.data == "support":
        support_text = (
            "💖 **Поддержать проект**\n\n"
            "Если School Helper помогает тебе, ты можешь поддержать развитие бота:\n\n"
            "• Расскажи о боте друзьям и одноклассникам\n"
            "• Оставь отзыв (кнопка в главном меню)\n"
            "• Предложи идеи для новых функций\n\n"
            "В будущем здесь могут появиться другие способы поддержки!\n\n"
            "Спасибо, что ты с нами! 🙏"
        )
        
        support_keyboard = [[InlineKeyboardButton("⬅ Назад", callback_data="about")]]
        await safe_edit_message(query, support_text, InlineKeyboardMarkup(support_keyboard))
    elif query.data == "back_main":
        await safe_edit_message(query, "Главное меню:", main_menu())

# -------------------- CANCEL HANDLER --------------------

async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Отмена текущего действия"""
    await update.message.reply_text(
        "Действие отменено. Возвращаюсь в главное меню.",
        reply_markup=main_menu()
    )
    return ConversationHandler.END

# -------------------- MAIN --------------------

def main():
    # Создаем приложение
    app = ApplicationBuilder().token(TOKEN).build()

    # Восстанавливаем напоминания для всех пользователей при запуске
    if app.job_queue:
        cursor.execute("SELECT telegram_id, reminder_time FROM users WHERE reminders_enabled = 1")
        users_with_reminders = cursor.fetchall()
        
        for user_id, reminder_time in users_with_reminders:
            schedule_daily_reminder(app.job_queue, user_id, reminder_time)
            logger.info(f"Восстановлено напоминание для пользователя {user_id} на {reminder_time}")

    # Conversation handler для установки времени напоминания
    reminder_time_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(set_reminder_time_start, pattern="^set_reminder_time$")],
        states={
            WAITING_FOR_TIME: [MessageHandler(filters.TEXT & ~filters.COMMAND, set_reminder_time_save)]
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Conversation handler для чек-ина
    checkin_conv = ConversationHandler(
        entry_points=[
            CallbackQueryHandler(start_checkin, pattern="^checkin$"),
            CallbackQueryHandler(force_checkin, pattern="^force_checkin$")
        ],
        states={
            CHECK_MOOD: [CallbackQueryHandler(save_mood, pattern="^mood_\\d+$")],
            CHECK_STRESS: [CallbackQueryHandler(save_stress, pattern="^stress_\\d+$")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Conversation handler для теста на темперамент
    test_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_test, pattern="^test$")],
        states={
            TEMPERAMENT_TEST: [CallbackQueryHandler(handle_test, pattern="^[0-3]$")],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # Conversation handler для отзывов
    feedback_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(start_feedback, pattern="^feedback$")],
        states={
            FEEDBACK: [MessageHandler(filters.TEXT & ~filters.COMMAND, save_feedback)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    # ВАЖНО: порядок добавления обработчиков имеет значение!
    # Сначала добавляем ConversationHandler'ы, потом общие обработчики
    
    # 1. Сначала команды
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("reviews", view_reviews))
    
    # 2. Потом ConversationHandler'ы
    app.add_handler(reminder_time_conv)
    app.add_handler(checkin_conv)
    app.add_handler(test_conv)
    app.add_handler(feedback_conv)
    
    # 3. Потом общие CallbackQueryHandler'ы (самые общие - в конце)
    app.add_handler(CallbackQueryHandler(psychology_handler, pattern="^(psycho_menu|psy_.*)$"))
    app.add_handler(CallbackQueryHandler(literature_handler, pattern="^(literature_menu|lit_.*)$"))
    app.add_handler(CallbackQueryHandler(help_handler, pattern="^(help_menu|help_.*)$"))
    app.add_handler(CallbackQueryHandler(menu_handler, pattern="^(about|support|stats|reminder_settings|reminder_on|reminder_off|back_main)$"))

    logger.info("🚀 School Helper 2.3 запущен")
    logger.info("✅ Добавлен новый раздел: Куда обращаться? (телефоны доверия)")
    logger.info("✅ Обновлен порядок кнопок: тест после психологии")
    logger.info("✅ Обновлены контакты: только Санкт-Петербург")
    logger.info("✅ Все обработчики зарегистрированы в правильном порядке")
    
    app.run_polling()

if __name__ == "__main__":
    main()