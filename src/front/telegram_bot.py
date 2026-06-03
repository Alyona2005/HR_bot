"""Telegram бот фронтенд"""
from aiogram import Bot, Dispatcher, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message, KeyboardButton, ReplyKeyboardMarkup, ReplyKeyboardRemove
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
import logging
from typing import List

from .base import FrontendBase
from src.back.engine import SearchEngine
from src.back.models import SearchQuery
from src.back.config.loader import TelegramConfig
from src import __version__

logger = logging.getLogger(__name__)

class SearchStates(StatesGroup):
    """Состояния диалога поиска"""
    waiting_specialty = State()
    waiting_skills = State()
    waiting_experience = State()

class TelegramBotFrontend(FrontendBase):
    """Фронтенд на базе Telegram бота"""
    
    def __init__(self, config: TelegramConfig, engine: SearchEngine):
        self.config = config
        self.engine = engine
        
        # Инициализация бота
        session = AiohttpSession(proxy=config.proxy) if config.proxy else None
        self.bot = Bot(
            token=config.bot_token,
            session=session,
            default=DefaultBotProperties(parse_mode="HTML")
        )
        self.dp = Dispatcher()
        
        # Регистрация обработчиков
        self._register_handlers()
    
    async def set_20(self, message: Message):
        """Установка порога 20%"""
        self.engine.set_user_threshold(message.from_user.id, 20)
        await message.answer(
            "✅ Порог 20% - Широкий поиск", 
            reply_markup=self.main_menu_keyboard()
        )

    async def set_50(self, message: Message):
        """Установка порога 50%"""
        self.engine.set_user_threshold(message.from_user.id, 50)
        await message.answer(
            "✅ Порог 50% - Средний", 
            reply_markup=self.main_menu_keyboard()
        )

    async def set_80(self, message: Message):
        """Установка порога 80%"""
        self.engine.set_user_threshold(message.from_user.id, 80)
        await message.answer(
            "✅ Порог 80% - Строгий", 
            reply_markup=self.main_menu_keyboard()
        )

    async def set_100(self, message: Message):
        """Установка порога 100%"""
        self.engine.set_user_threshold(message.from_user.id, 100)
        await message.answer(
            "✅ Порог 100% - Идеальный", 
            reply_markup=self.main_menu_keyboard()
        )

    def _register_handlers(self):
        """Регистрация всех обработчиков сообщений"""
        # Главное меню и настройки
        self.dp.message(Command("start"))(self.cmd_start)
        self.dp.message(F.text == "⚙️ Настройки релевантности")(self.settings_menu)
        
        # Исправленные обработчики порога - точное совпадение с текстом кнопки
        self.dp.message(F.text == "20% - Широкий поиск")(self.set_20)
        self.dp.message(F.text == "50% - Средний")(self.set_50)
        self.dp.message(F.text == "80% - Строгий")(self.set_80)
        self.dp.message(F.text == "100% - Идеальный")(self.set_100)
        
        self.dp.message(F.text == "◀ Назад в меню")(self.back_main)
        
        # Поиск
        self.dp.message(F.text == "🔍 Начать поиск")(self.start_search)
        self.dp.message(SearchStates.waiting_specialty, F.text == "◀ Назад")(self.back_start)
        self.dp.message(SearchStates.waiting_specialty, F.text != "◀ Назад")(self.get_specialty)
        self.dp.message(SearchStates.waiting_skills, F.text == "◀ Назад")(self.back_spec)
        self.dp.message(SearchStates.waiting_skills, F.text != "◀ Назад")(self.get_skills)
        self.dp.message(SearchStates.waiting_experience, F.text == "◀ Назад")(self.back_skills)
        self.dp.message(SearchStates.waiting_experience, F.text != "◀ Назад")(self.get_experience)
        
        # Обработчик по умолчанию
        self.dp.message()(self.echo_all)
    
    # ============ Клавиатуры ============
    
    @staticmethod
    def back_keyboard():
        """Клавиатура с кнопкой Назад"""
        return ReplyKeyboardMarkup(
            keyboard=[[KeyboardButton(text="◀ Назад")]], 
            resize_keyboard=True
        )
    
    @staticmethod
    def main_menu_keyboard():
        """Главное меню"""
        return ReplyKeyboardMarkup(keyboard=[
            [KeyboardButton(text="🔍 Начать поиск")],
            [KeyboardButton(text="⚙️ Настройки релевантности")]
        ], resize_keyboard=True)
    
    @staticmethod
    def threshold_settings_keyboard():
        """Меню настройки порога"""
        return ReplyKeyboardMarkup(keyboard=[
            [KeyboardButton(text="20% - Широкий поиск")],
            [KeyboardButton(text="50% - Средний")],
            [KeyboardButton(text="80% - Строгий")],
            [KeyboardButton(text="100% - Идеальный")],
            [KeyboardButton(text="◀ Назад в меню")]
        ], resize_keyboard=True)
    
    # ============ Вспомогательные методы ============
    
    @staticmethod
    def parse_skills_list(text: str) -> List[str]:
        """Парсинг списка навыков из текста"""
        if ',' in text:
            return [s.strip() for s in text.split(',') if len(s.strip()) > 1]
        else:
            return [s for s in text.split() if len(s) > 1]
    
    # ============ Обработчики команд ============
    
    async def cmd_start(self, message: Message, state: FSMContext):
        """Обработчик команды /start"""
        await state.clear()
        uid = message.from_user.id
        threshold = self.engine.get_user_threshold(uid)
        await message.answer(
            f"✨ *Доброго времени суток!* ✨\n\n"
            f"Я — HR-бот, который поможет найти подходящих кандидатов.\n"
            f"Просто расскажите, кого ищете, а я сделаю всё остальное.\n\n"
            f"🔍 *Что я умею:*\n"
            f"• Анализировать резюме по специальности, навыкам и опыту\n"
            f"• Использовать искусственный интеллект GigaChat для честной оценки\n"
            f"• Показывать *релевантность* кандидата — насколько он подходит (от 0 до 100%)\n"
            f"• Давать прямые ссылки на резюме\n\n"
            f"⚙️ *Настройки:* вы сами решаете, с какого процента релевантности показывать кандидатов (20%, 50%, 80%, 100%).\n\n"
            f"👇 *Нажмите «Начать поиск», и я задам несколько вопросов.*\n"
            f"Удачи в поиске! 🍀",
            reply_markup=self.main_menu_keyboard(),
            parse_mode='Markdown'
        )
    
    async def settings_menu(self, message: Message, state: FSMContext):
        """Меню настроек"""
        await state.clear()
        await message.answer(
            "Выберите минимальный процент релевантности :", 
            reply_markup=self.threshold_settings_keyboard()
        )
    
    async def set_threshold(self, message: Message, value: int):
        """Установка порога соответствия"""
        self.engine.set_user_threshold(message.from_user.id, value)
        await message.answer(
            f"✅ Порог соответствия (релевантность) установлен на {value}%", 
            reply_markup=self.main_menu_keyboard()
        )
    
    async def back_main(self, message: Message, state: FSMContext):
        """Возврат в главное меню"""
        await self.cmd_start(message, state)
    
    # ============ Обработчики поиска ============
    
    async def start_search(self, message: Message, state: FSMContext):
        """Начало поиска - шаг 1"""
        await state.set_state(SearchStates.waiting_specialty)
        await message.answer(
            "📌 <b>Шаг 1 из 3: Какая специальность?</b>\n"
            "Например: Python разработчик",
            reply_markup=self.back_keyboard()
        )
    
    async def back_start(self, message: Message, state: FSMContext):
        """Отмена поиска"""
        await state.clear()
        await self.cmd_start(message, state)
    
    async def get_specialty(self, message: Message, state: FSMContext):
        """Получение специальности - шаг 2"""
        raw = message.text
        await state.update_data(spec_raw=raw)
        await state.set_state(SearchStates.waiting_skills)
        await message.answer(
            f"✅ Специальность: {raw}\n\n"
            f"📌 <b>Шаг 2 из 3: Требуемые навыки (через запятую)</b>\n"
            f"Например: Python, SQL, Docker",
            reply_markup=self.back_keyboard()
        )
    
    async def back_spec(self, message: Message, state: FSMContext):
        """Возврат к шагу 1"""
        await state.set_state(SearchStates.waiting_specialty)
        await message.answer(
            "🔄 Вернулись к выбору специальности", 
            reply_markup=self.back_keyboard()
        )
    
    async def get_skills(self, message: Message, state: FSMContext):
        """Получение навыков - шаг 3"""
        raw = message.text
        skills = self.parse_skills_list(raw)
        await state.update_data(skills_raw=raw, skills_list=skills)
        await state.set_state(SearchStates.waiting_experience)
        await message.answer(
            f"✅ Навыки: {raw}\n\n"
            f"📌 <b>Шаг 3 из 3: Минимальный опыт работы (лет)</b>\n"
            f"Например: 3",
            reply_markup=self.back_keyboard()
        )
    
    async def back_skills(self, message: Message, state: FSMContext):
        """Возврат к шагу 2"""
        await state.set_state(SearchStates.waiting_skills)
        await message.answer(
            "🔄 Вернулись к выбору навыков", 
            reply_markup=self.back_keyboard()
        )
    
    async def get_experience(self, message: Message, state: FSMContext):
        """Получение опыта и выполнение поиска"""
        # Валидация ввода
        try:
            exp = float(message.text.replace(',', '.'))
            if exp < 0 or exp > 50:
                raise ValueError
        except:
            await message.answer(
                "❌ Пожалуйста, введите число от 0 до 60", 
                reply_markup=self.back_keyboard()
            )
            return
        
        # Получаем данные из состояния
        data = await state.get_data()
        spec_raw = data.get('spec_raw', '')
        skills_raw = data.get('skills_raw', '')
        skills_list = data.get('skills_list', [])
        await state.clear()
        
        threshold = self.engine.get_user_threshold(message.from_user.id)
        
        # Сообщаем о начале поиска
        await message.answer(
            f"🔍 <b>Параметры поиска:</b>\n"
            f"• Специальность: {spec_raw}\n"
            f"• Навыки: {skills_raw}\n"
            f"• Минимальный опыт: {exp} лет\n"
            f"• Порог релевантности: {threshold}%\n\n"
            f"⏳ Выполняю поиск с использованием ИИ...",
            reply_markup=ReplyKeyboardRemove()
        )
        
        # Создаем запрос и выполняем поиск
        query = SearchQuery(
            specialty=spec_raw,
            skills=skills_list,
            experience_years=exp,
            threshold=threshold
        )
        
        response = await self.engine.search(query)
        
        # Проверяем результаты
        if response.is_empty:
            await message.answer(
                f"😕 По вашему запросу не найдено резюме с соответствием ≥{threshold}%\n\n"
                f"💡 <b>Рекомендации:</b>\n"
                f"• Попробуйте снизить порог соответствия в настройках\n"
                f"• Измените формулировку специальности\n"
                f"• Уменьшите список требуемых навыков\n\n"
                f"Для нового поиска нажмите /start"
            )
            return
        
        # Формируем ответ с результатами
        ans = f"📊 <b>Результаты поиска (порог {threshold}%):</b>\n"
        ans += f"Найдено резюме: {len(response.results)}\n\n"
        
        for i, result in enumerate(response.top_results, 1):
            ans += f"{i}. 🎯 <b>{result.title}</b>\n"
            ans += f"   📈 Релевантность: {result.match_percent}%\n"
            ans += f"   ⭐ Опыт работы: {result.experience:.1f} лет\n"
            ans += f"   🛠 Навыки: {result.skills}\n"
            ans += f"   🔗 <a href='{result.url}'>Ссылка на резюме</a>\n\n"
        
        ans += "✨ <i>Желаю найти идеального сотрудника!</i>\n"
        ans += "Для нового поиска нажмите /start"
        
        await message.answer(ans, disable_web_page_preview=True)
    
    async def echo_all(self, message: Message):
        """Обработчик всех остальных сообщений"""
        logger.debug(f"Получено необработанное сообщение: {message.text}")
        await message.answer(
            "🤔 Я не знаю, как обработать это сообщение.\n"
            "Пожалуйста, используйте команды из меню или нажмите /start"
        )
    
    # ============ Методы жизненного цикла ============
    
    async def start(self):
        """Запуск бота"""
        # Инициализируем движок
        self.engine.initialize()
        
        # Получаем информацию о боте
        bot_info = await self.bot.get_me()
        logger.info(f"Бот запущен: {bot_info.first_name} (@{bot_info.username})")
        print(f"✅ Успешное подключение к Telegram API")
        print(f"🤖 Бот: {bot_info.first_name} (@{bot_info.username})")
        print(f"🚀 Бот запущен и готов к работе...")
        
        # Очищаем очередь сообщений и запускаем поллинг
        await self.bot.delete_webhook(drop_pending_updates=True)
        await self.dp.start_polling(self.bot)
    
    async def stop(self):
        """Остановка бота"""
        logger.info("Останавливаем бота...")
        await self.bot.session.close()
        print("👋 Бот остановлен")
