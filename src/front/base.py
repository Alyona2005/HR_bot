"""Базовый интерфейс для всех фронтендов"""
from abc import ABC, abstractmethod

class FrontendBase(ABC):
    """Абстрактный фронтенд"""
    
    @abstractmethod
    async def start(self):
        """Запуск фронтенда"""
        pass
    
    @abstractmethod
    async def stop(self):
        """Остановка фронтенда"""
        pass
