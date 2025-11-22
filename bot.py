import asyncio
import logging
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import Database
from portfolio import PortfolioTracker
from config import BOT_TOKEN

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()
db = Database()

# Состояния FSM
class PortfolioStates(StatesGroup):
    waiting_for_exchange = State()
    waiting_for_api_key = State()
    waiting_for_api_secret = State()

# Клавиатуры
def get_main_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="📊 Получить P&L"), KeyboardButton(text="⚙️ Настройки")],
            [KeyboardButton(text="📈 История"), KeyboardButton(text="❓ Помощь")]
        ],
        resize_keyboard=True
    )

def get_settings_keyboard():
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="🔑 Изменить API ключ"), KeyboardButton(text="🗑️ Удалить данные")],
            [KeyboardButton(text="🔙 Назад")]
        ],
        resize_keyboard=True
    )

def get_exchange_keyboard():
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Binance", callback_data="exchange_binance")],
            [InlineKeyboardButton(text="Bybit", callback_data="exchange_bybit")]
        ]
    )

# Команда /start
@dp.message(Command("start"))
async def cmd_start(message: Message):
    await message.answer(
        "🤖 Добро пожаловать в Personal Portfolio Tracker!\n\n"
        "Для начала работы настрой API ключи в настройках.",
        reply_markup=get_main_keyboard()
    )

# Настройки
@dp.message(F.text == "⚙️ Настройки")
async def settings_menu(message: Message):
    await message.answer("Настройки:", reply_markup=get_settings_keyboard())

# Назад
@dp.message(F.text == "🔙 Назад")
async def back_to_main(message: Message):
    await message.answer("Главное меню:", reply_markup=get_main_keyboard())

# Выбор биржи
@dp.callback_query(F.data.startswith("exchange_"))
async def process_exchange_selection(callback: types.CallbackQuery, state: FSMContext):
    exchange = callback.data.split('_')[1]
    await state.update_data(exchange=exchange)
    await state.set_state(PortfolioStates.waiting_for_api_key)
    await callback.message.edit_text(f"Выбрана биржа: {exchange.upper()}\n\nВведи API Key:")
    await callback.answer()

# Начало настройки API
@dp.message(F.text == "🔑 Изменить API ключ")
async def start_api_setup(message: Message, state: FSMContext):
    await state.set_state(PortfolioStates.waiting_for_exchange)
    await message.answer("Выбери биржу:", reply_markup=get_exchange_keyboard())

# Получение API ключа
@dp.message(PortfolioStates.waiting_for_api_key)
async def process_api_key(message: Message, state: FSMContext):
    if len(message.text.strip()) < 10:
        await message.answer("Слишком короткий API ключ! Введи корректный ключ:")
        return
    
    await state.update_data(api_key=message.text.strip())
    await state.set_state(PortfolioStates.waiting_for_api_secret)
    await message.answer("Теперь введи Secret Key:")

# Сохранение ключей
@dp.message(PortfolioStates.waiting_for_api_secret)
async def process_api_secret(message: Message, state: FSMContext):
    user_data = await state.get_data()
    api_key = user_data['api_key']
    api_secret = message.text.strip()
    exchange = user_data.get('exchange', 'binance')
    
    print(f"🔧 Debug: Saving keys for {exchange}, API Key: {api_key[:10]}...")
    
    try:
        tracker = PortfolioTracker(api_key, api_secret, exchange)
        is_valid = await tracker.validate_api_keys()
        
        if is_valid:
            await db.add_user(message.from_user.id, api_key, api_secret, exchange)
            await message.answer(
                f"✅ API ключи для {exchange.upper()} сохранены!",
                reply_markup=get_main_keyboard()
            )
        
    except Exception as e:
        await message.answer(
            f"❌ Ошибка: {e}\n\nПопробуй еще раз.",
            reply_markup=get_main_keyboard()
        )
    
    await state.clear()

# Получение P&L
@dp.message(F.text == "📊 Получить P&L")
async def get_pnl(message: Message):
    print(f"🔧 Debug: Getting P&L for user {message.from_user.id}")
    
    user_data = await db.get_user(message.from_user.id)
    
    if not user_data:
        await message.answer("❌ API ключи не настроены!", reply_markup=get_main_keyboard())
        return
    
    api_key, api_secret, exchange = user_data
    print(f"🔧 Debug: User data from DB - exchange: {exchange}, api_key: {api_key[:10]}...")
    
    try:
        tracker = PortfolioTracker(api_key, api_secret, exchange)
        
        print("🔧 Debug: Validating API keys...")
        is_valid = await tracker.validate_api_keys()
        if not is_valid:
            await message.answer("❌ API ключи недействительны!", reply_markup=get_main_keyboard())
            return
        
        print("🔧 Debug: Calculating P&L...")
        total_balance, pnl_absolute, pnl_percentage = await tracker.calculate_pnl()
        
        await db.save_portfolio_snapshot(message.from_user.id, total_balance, pnl_absolute)
        
        pnl_text = (
            f"📊 **Твой портфель на {exchange.upper()}**\n\n"
            f"💵 Баланс: ${total_balance:.2f}\n"
            f"💰 P&L: ${pnl_absolute:+.2f} ({pnl_percentage:+.2f}%)"
        )
        
        await message.answer(pnl_text)
        
    except Exception as e:
        print(f"🔧 Debug: Error in get_pnl: {e}")
        await message.answer(f"❌ Ошибка: {e}")

# Удаление данных
@dp.message(F.text == "🗑️ Удалить данные")
async def delete_user_data(message: Message):
    await db.delete_user(message.from_user.id)
    await message.answer("✅ Данные удалены!", reply_markup=get_main_keyboard())

# Помощь
@dp.message(F.text == "❓ Помощь")
async def cmd_help(message: Message):
    await message.answer("Помощь: настрой API ключи в настройках")

# Запуск бота
async def main():
    await db.create_tables()
    print("✅ Bot started with debug mode")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())