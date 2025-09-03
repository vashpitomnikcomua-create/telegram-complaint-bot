import gspread
from datetime import datetime
from telegram import Update, ReplyKeyboardMarkup, ReplyKeyboardRemove, BotCommand
from telegram.ext import (
    Application,
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
    ConversationHandler,
)

# --- НАЛАШТУВАННЯ ---
TOKEN = "7568584973:AAEHw4FByMvHfZl7TxD_I4nv0EA9qU-LcuI"
GOOGLE_SHEET_NAME = 'Скарги клієнтів'

# --- СТАНИ ДІАЛОГУ ---
(GET_ORDER, GET_ASSEMBLER, GET_PACKER, GET_COMPENSATION, CONFIRMATION) = range(5)

# --- ПІДКЛЮЧЕННЯ ДО GOOGLE ТАБЛИЦІ ---
try:
    gc = gspread.service_account(filename='credentials.json')
    sh = gc.open(GOOGLE_SHEET_NAME)
    worksheet = sh.sheet1
    print("Успішно підключено до Google Таблиці.")
except Exception as e:
    print(f"Помилка підключення до Google Таблиці: {e}")
    exit()

# --- ФУНКЦІЯ ДЛЯ НАЛАШТУВАННЯ КОМАНД ПІСЛЯ ЗАПУСКУ ---
async def post_init(application: Application) -> None:
    """Ця функція виконується один раз після запуску для налаштування команд."""
    commands = [
        BotCommand("add", "Додати нову скаргу"),
        BotCommand("cancel", "Скасувати поточну дію")
    ]
    await application.bot.set_my_commands(commands)
    print("Команди бота успішно зареєстровано!")

# --- ФУНКЦІЇ ДІАЛОГУ ---

async def start_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        'Починаємо процес додавання нової скарги.\n'
        'Надішліть /cancel, щоб скасувати в будь-який момент.\n\n'
        'Будь ласка, введіть номер замовлення:'
    )
    return GET_ORDER

async def get_order_id(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['order_id'] = update.message.text
    await update.message.reply_text('Добре. Тепер введіть прізвище збирача:')
    return GET_ASSEMBLER

async def get_assembler(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['assembler'] = update.message.text
    await update.message.reply_text('Добре. Тепер введіть прізвище пакувальника:')
    return GET_PACKER

async def get_packer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    context.user_data['packer'] = update.message.text
    await update.message.reply_text('Добре. Тепер вкажіть суму компенсації (лише число):')
    return GET_COMPENSATION

async def get_compensation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    text = update.message.text
    if not text.isdigit():
        await update.message.reply_text('Це не схоже на число. Будь ласка, введіть суму цифрами:')
        return GET_COMPENSATION

    context.user_data['compensation'] = int(text)
    
    data = context.user_data
    confirmation_message = (
        f"Будь ласка, перевірте введені дані:\n\n"
        f"Номер замовлення: {data['order_id']}\n"
        f"Збирач: {data['assembler']}\n"
        f"Пакувальник: {data['packer']}\n"
        f"Сума компенсації: {data['compensation']}\n\n"
        f"Все вірно?"
    )
    
    keyboard = [['Так', 'Ні']]
    await update.message.reply_text(
        confirmation_message,
        reply_markup=ReplyKeyboardMarkup(keyboard, one_time_keyboard=True, resize_keyboard=True),
    )
    return CONFIRMATION

async def process_confirmation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    user_choice = update.message.text
    if user_choice.lower() == 'так':
        try:
            data = context.user_data
            current_date = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            row = [current_date, data['order_id'], data['assembler'], data['packer'], data['compensation']]
            worksheet.append_row(row)
            await update.message.reply_text(
                '✅ Готово! Дані успішно збережено в таблицю.',
                reply_markup=ReplyKeyboardRemove()
            )
        except Exception as e:
            await update.message.reply_text(
                f'❌ Сталася помилка під час запису в таблицю: {e}',
                reply_markup=ReplyKeyboardRemove()
            )
    else:
        await update.message.reply_text(
            'Дію скасовано. Дані не було збережено.',
            reply_markup=ReplyKeyboardRemove()
        )

    context.user_data.clear()
    return ConversationHandler.END

async def cancel_conversation(update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
    await update.message.reply_text(
        'Процес додавання скарги скасовано.',
        reply_markup=ReplyKeyboardRemove()
    )
    context.user_data.clear()
    return ConversationHandler.END

# --- ОСНОВНА ЧАСТИНА ЗАПУСКУ ---
def main() -> None:
    """Основна функція, яка створює та запускає бота."""
    
    # Використовуємо ApplicationBuilder для чистого налаштування
    application = (
        ApplicationBuilder()
        .token(TOKEN)
        .post_init(post_init)  # Додаємо нашу функцію для реєстрації команд
        .build()
    )

    # Створюємо обробник діалогів
    conversation_handler = ConversationHandler(
        entry_points=[CommandHandler('add', start_conversation)],
        states={
            GET_ORDER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_order_id)],
            GET_ASSEMBLER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_assembler)],
            GET_PACKER: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_packer)],
            GET_COMPENSATION: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_compensation)],
            CONFIRMATION: [MessageHandler(filters.Regex('^(Так|Ні|так|ні)$'), process_confirmation)],
        },
        fallbacks=[CommandHandler('cancel', cancel_conversation)],
    )

    application.add_handler(conversation_handler)
    
    print("Основний бот запущено... Натисніть Ctrl+C для зупинки.")
    
    # Запускаємо бота (цей метод сам керує циклом)
    application.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == '__main__':
    main()