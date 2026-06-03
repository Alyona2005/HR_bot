"""Пакет фронтендов (интерфейсов)"""
from .base import FrontendBase
from .telegram_bot import TelegramBotFrontend

__all__ = ['FrontendBase', 'TelegramBotFrontend']
