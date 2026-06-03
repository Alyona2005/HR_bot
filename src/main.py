"""Главный модуль - оркестратор приложения"""
import asyncio
import logging
from pathlib import Path
from typing import List

from src import __version__
from src.back.config.loader import (
    ConfigLoader, AppConfig, DataSourceType, AIType, FrontendType
)
from src.back.data.csv_source import CSVDataSource
from src.back.data.base import ResumeDataSource
from src.back.ai.gigachat import GigaChatMatcher
from src.back.ai.keyword import KeywordMatcher
from src.back.ai.base import AIMatcher
from src.back.engine import SearchEngine
from src.front.telegram_bot import TelegramBotFrontend
from src.front.base import FrontendBase

logger = logging.getLogger(__name__)

class Application:
    """Основной класс приложения, управляющий всеми компонентами"""
    
    def __init__(self, config: AppConfig):
        self.config = config
        self.frontends: List[FrontendBase] = []
        self.search_engine: SearchEngine = None
        
        # Настраиваем логирование
        self._setup_logging()
    
    def _setup_logging(self):
        """Настройка логирования из конфига"""
        log_level = getattr(logging, self.config.app.log_level.upper(), logging.INFO)
        logging.basicConfig(
            level=log_level,
            format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        logger.info(f"Уровень логирования: {self.config.app.log_level}")
    
    def _create_data_source(self) -> ResumeDataSource:
        """Создать источник данных согласно конфигурации"""
        ds_config = self.config.data_source
        
        if ds_config.type == DataSourceType.CSV:
            if not ds_config.csv:
                raise ValueError("CSV конфигурация отсутствует")
            
            # Путь может быть абсолютным или относительным (от корня проекта)
            csv_path = Path(ds_config.csv.path)
            if not csv_path.is_absolute():
                csv_path = Path(__file__).parent.parent / csv_path
            
            logger.info(f"Инициализация CSV источника данных: {csv_path}")
            return CSVDataSource(str(csv_path))
        
        else:
            raise ValueError(f"Неподдерживаемый тип источника данных: {ds_config.type}")
    
    def _create_ai_matcher(self) -> AIMatcher:
        """Создать AI компонент согласно конфигурации"""
        ai_config = self.config.ai
        
        if ai_config.type == AIType.GIGACHAT:
            if not ai_config.gigachat or not ai_config.gigachat.is_configured:
                if ai_config.fallback_to_keyword:
                    logger.warning("GigaChat не настроен, используем KeywordMatcher")
                    return KeywordMatcher()
                else:
                    raise ValueError("GigaChat не настроен, а fallback отключён")
            
            logger.info("Инициализация GigaChat матчера")
            proxy = None
            telegram_configs = self.config.get_telegram_configs()
            if telegram_configs:
                proxy = telegram_configs[0][1].proxy
            
            logger.info(f"Инициализация GigaChat матчера (прокси: {proxy or 'нет'})")
            return GigaChatMatcher(
                credentials=ai_config.gigachat.credentials,
                proxy=proxy
            )
        
        elif ai_config.type == AIType.KEYWORD:
            logger.info("Инициализация Keyword матчера")
            return KeywordMatcher()
        
        else:
            raise ValueError(f"Неподдерживаемый тип AI: {ai_config.type}")
    
    def _create_frontends(self) -> List[FrontendBase]:
        """Создать все включенные фронтенды"""
        frontends = []
        
        for frontend_config in self.config.get_enabled_frontends():
            if frontend_config.type == FrontendType.TELEGRAM:
                if not frontend_config.telegram:
                    logger.error("Telegram конфигурация отсутствует, пропускаем")
                    continue
                
                logger.info("Создание Telegram фронтенда")
                frontend = TelegramBotFrontend(
                    config=frontend_config.telegram,
                    engine=self.search_engine
                )
                frontends.append(frontend)
            
            # Здесь будут другие типы фронтендов
            # elif frontend_config.type == FrontendType.VK:
            #     frontend = VKBotFrontend(frontend_config.vk, self.search_engine)
            #     frontends.append(frontend)
            
            else:
                logger.warning(f"Неподдерживаемый тип фронтенда: {frontend_config.type}")
        
        return frontends
    
    async def initialize(self):
        """Инициализация всех компонентов приложения"""
        logger.info(f"=" * 50)
        logger.info(f"Запуск HHru Bot v{__version__}")
        logger.info(f"=" * 50)
        
        if self.config.app.debug:
            logger.info("🐛 Режим отладки включен")
        
        # 1. Создаём источник данных
        logger.info("📂 Инициализация источника данных...")
        try:
            data_source = self._create_data_source()
            logger.info(f"✅ Источник данных: {type(data_source).__name__}")
        except Exception as e:
            logger.error(f"❌ Ошибка создания источника данных: {e}")
            raise
        
        # 2. Создаём AI компонент
        logger.info("🤖 Инициализация AI компонента...")
        try:
            ai_matcher = self._create_ai_matcher()
            logger.info(f"✅ AI матчер: {type(ai_matcher).__name__}")
        except Exception as e:
            logger.error(f"❌ Ошибка создания AI компонента: {e}")
            raise
        
        # 3. Создаём поисковый движок
        logger.info("🔍 Инициализация поискового движка...")
        self.search_engine = SearchEngine(
            data_source=data_source,
            ai_matcher=ai_matcher,
            default_threshold=self.config.search.default_threshold,
            ai_weight=self.config.search.ai_weight,
            experience_weight=self.config.search.experience_weight
        )
        logger.info(f"✅ Поисковый движок создан "
                   f"(порог={self.config.search.default_threshold}%, "
                   f"вес AI={self.config.search.ai_weight}, "
                   f"вес опыта={self.config.search.experience_weight})")
        
        # 4. Инициализируем данные
        self.search_engine.initialize()
        
        # 5. Создаём фронтенды
        logger.info("📱 Создание фронтендов...")
        self.frontends = self._create_frontends()
        
        if not self.frontends:
            logger.warning("⚠️ Нет включенных фронтендов! Добавьте хотя бы один в config.json")
            return
        
        logger.info(f"✅ Создано фронтендов: {len(self.frontends)}")
        for frontend in self.frontends:
            logger.info(f"   - {type(frontend).__name__}")
        
        logger.info(f"✅ Приложение успешно инициализировано")
    
    async def start(self):
        """Запуск всех фронтендов"""
        if not self.frontends:
            logger.error("❌ Нет фронтендов для запуска")
            return
        
        logger.info(f"🚀 Запуск {len(self.frontends)} фронтендов...")
        
        # Запускаем все фронтенды параллельно
        tasks = [frontend.start() for frontend in self.frontends]
        await asyncio.gather(*tasks)
    
    async def stop(self):
        """Остановка всех фронтендов"""
        logger.info("🛑 Остановка приложения...")
        for frontend in self.frontends:
            try:
                await frontend.stop()
            except Exception as e:
                logger.error(f"Ошибка при остановке {type(frontend).__name__}: {e}")
        logger.info("✅ Приложение остановлено")

async def main():
    """Точка входа в приложение"""
    app = None
    try:
        # Загружаем конфигурацию
        config_path = Path(__file__).parent.parent / "config.json"
        logger.info(f"📋 Загрузка конфигурации из {config_path}")
        config = ConfigLoader.load(str(config_path))
        
        # Создаём и запускаем приложение
        app = Application(config)
        await app.initialize()
        await app.start()
        
    except FileNotFoundError as e:
        logger.error(f"❌ Файл не найден: {e}")
        print(f"❌ Ошибка: {e}")
        print(f"💡 Убедитесь, что файл config.json существует в корне проекта")
    except ValueError as e:
        logger.error(f"❌ Ошибка конфигурации: {e}")
        print(f"❌ Ошибка конфигурации: {e}")
        print(f"💡 Проверьте правильность заполнения config.json")
    except KeyboardInterrupt:
        logger.info("👋 Приложение остановлено пользователем")
        print("\n👋 До свидания!")
    except Exception as e:
        logger.exception(f"💥 Критическая ошибка: {e}")
        print(f"❌ Критическая ошибка: {e}")
    finally:
        if app:
            await app.stop()

if __name__ == "__main__":
    asyncio.run(main())
