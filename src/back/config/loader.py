"""Загрузчик конфигурации из config.json"""
import json
import os
from dataclasses import dataclass
from typing import Optional, List
from enum import Enum

class DataSourceType(str, Enum):
    CSV = "csv"
    # Будущие типы:
    # HH_API = "hh_api"
    # DATABASE = "database"

class AIType(str, Enum):
    GIGACHAT = "gigachat"
    KEYWORD = "keyword"
    # Будущие типы:
    # OPENAI = "openai"
    # YANDEXGPT = "yandexgpt"

class FrontendType(str, Enum):
    TELEGRAM = "telegram"
    # Будущие типы:
    # VK = "vk"
    # WEB = "web"

@dataclass
class TelegramConfig:
    """Конфигурация Telegram бота"""
    bot_token: str
    proxy: Optional[str] = None
    
    def __post_init__(self):
        if not self.bot_token or self.bot_token == "YOUR_BOT_TOKEN":
            raise ValueError(
                "Не задан токен Telegram бота. "
                "Укажите реальный токен в config.json"
            )

@dataclass
class CSVDataSourceConfig:
    """Конфигурация CSV источника данных"""
    path: str = "data/resumes.csv"

@dataclass
class DataSourceConfig:
    """Конфигурация источника данных"""
    type: DataSourceType
    csv: Optional[CSVDataSourceConfig] = None
    
    def __post_init__(self):
        if isinstance(self.type, str):
            self.type = DataSourceType(self.type)
        
        if self.type == DataSourceType.CSV and self.csv is None:
            self.csv = CSVDataSourceConfig()

@dataclass
class GigaChatConfig:
    """Конфигурация GigaChat API"""
    credentials: str
    
    @property
    def is_configured(self) -> bool:
        return (self.credentials and 
                self.credentials != "YOUR_GIGACHAT_TOKEN")

@dataclass
class AIConfig:
    """Конфигурация AI компонента"""
    type: AIType
    gigachat: Optional[GigaChatConfig] = None
    fallback_to_keyword: bool = True
    
    def __post_init__(self):
        if isinstance(self.type, str):
            self.type = AIType(self.type)

@dataclass
class FrontendConfig:
    """Конфигурация одного фронтенда"""
    type: FrontendType
    enabled: bool = True
    telegram: Optional[TelegramConfig] = None
    # Будущие конфигурации:
    # vk: Optional[VKConfig] = None
    # web: Optional[WebConfig] = None
    
    def __post_init__(self):
        if isinstance(self.type, str):
            self.type = FrontendType(self.type)
        
        # Валидация: для каждого типа фронтенда должна быть своя конфигурация
        if self.type == FrontendType.TELEGRAM and self.enabled:
            if self.telegram is None:
                raise ValueError(
                    "Для Telegram фронтенда необходимо указать секцию 'telegram'"
                )

@dataclass
class SearchConfig:
    """Конфигурация поиска"""
    default_threshold: int = 50
    ai_weight: float = 0.7
    experience_weight: float = 0.3
    
    def __post_init__(self):
        if not (0 <= self.default_threshold <= 100):
            raise ValueError(f"Порог должен быть от 0 до 100, получено: {self.default_threshold}")
        if not (0 <= self.ai_weight <= 1):
            raise ValueError(f"Вес AI должен быть от 0 до 1, получено: {self.ai_weight}")
        if not (0 <= self.experience_weight <= 1):
            raise ValueError(f"Вес опыта должен быть от 0 до 1, получено: {self.experience_weight}")
        
        # Проверяем, что сумма весов примерно равна 1
        total = self.ai_weight + self.experience_weight
        if abs(total - 1.0) > 0.01:
            raise ValueError(
                f"Сумма весов AI и опыта должна быть равна 1.0, "
                f"сейчас: {total}"
            )

@dataclass
class AppSettings:
    """Настройки приложения"""
    debug: bool = False
    log_level: str = "INFO"

@dataclass
class AppConfig:
    """Общая конфигурация приложения"""
    app: AppSettings
    data_source: DataSourceConfig
    ai: AIConfig
    frontends: List[FrontendConfig]
    search: SearchConfig
    
    def get_enabled_frontends(self) -> List[FrontendConfig]:
        """Получить список включенных фронтендов"""
        return [f for f in self.frontends if f.enabled]
    
    def get_telegram_configs(self) -> List[tuple[FrontendConfig, TelegramConfig]]:
        """Получить все включенные Telegram конфигурации"""
        result = []
        for f in self.get_enabled_frontends():
            if f.type == FrontendType.TELEGRAM and f.telegram:
                result.append((f, f.telegram))
        return result

class ConfigLoader:
    """
    Загрузчик конфигурации из JSON файла.
    Поддерживает расширенную конфигурацию всех компонентов.
    """
    
    @staticmethod
    def load(config_path: str = "config.json") -> AppConfig:
        """Загрузить конфигурацию из файла"""
        if not os.path.exists(config_path):
            raise FileNotFoundError(
                f"Файл конфигурации не найден: {config_path}\n"
                f"Создайте config.json на основе примера."
            )
        
        with open(config_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        # Парсим настройки приложения
        app_settings = AppSettings(**data.get('app', {}))
        
        # Парсим источник данных
        ds_data = data.get('data_source', {'type': 'csv'})
        csv_config = None
        if 'csv' in ds_data:
            csv_config = CSVDataSourceConfig(**ds_data['csv'])
        data_source = DataSourceConfig(
            type=ds_data.get('type', 'csv'),
            csv=csv_config
        )
        
        # Парсим AI
        ai_data = data.get('ai', {'type': 'keyword'})
        gigachat_config = None
        if 'gigachat' in ai_data:
            gigachat_config = GigaChatConfig(**ai_data['gigachat'])
        ai_config = AIConfig(
            type=ai_data.get('type', 'keyword'),
            gigachat=gigachat_config,
            fallback_to_keyword=ai_data.get('fallback_to_keyword', True)
        )
        
        # Парсим фронтенды
        frontends = []
        default_frontend = {
            'type': 'telegram', 
            'enabled': True,
            'telegram': {
                'bot_token': 'YOUR_BOT_TOKEN',
                'proxy': None
            }
        }
        
        for f_data in data.get('frontends', [default_frontend]):
            # Парсим вложенную конфигурацию для конкретного типа фронтенда
            telegram_config = None
            if 'telegram' in f_data:
                telegram_config = TelegramConfig(**f_data['telegram'])
            
            frontend = FrontendConfig(
                type=f_data.get('type', 'telegram'),
                enabled=f_data.get('enabled', True),
                telegram=telegram_config
            )
            frontends.append(frontend)
        
        # Парсим настройки поиска
        search_config = SearchConfig(**data.get('search', {}))
        
        return AppConfig(
            app=app_settings,
            data_source=data_source,
            ai=ai_config,
            frontends=frontends,
            search=search_config
        )
