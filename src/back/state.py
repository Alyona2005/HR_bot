"""Управление состоянием пользователей"""
from dataclasses import dataclass, field
from typing import Dict, Optional
from .models import SearchQuery

@dataclass
class UserState:
    """Состояние одного пользователя"""
    user_id: int
    threshold: int = 50
    current_query: Optional[SearchQuery] = None
    search_count: int = 0  # Счётчик поисков для аналитики

class StateManager:
    """
    Менеджер состояний всех пользователей.
    Хранит настройки и историю поиска в памяти.
    """
    
    def __init__(self, default_threshold: int = 50):
        self._states: Dict[int, UserState] = {}
        self.default_threshold = default_threshold
    
    def get_user_state(self, user_id: int) -> UserState:
        """Получить или создать состояние пользователя"""
        if user_id not in self._states:
            self._states[user_id] = UserState(
                user_id=user_id,
                threshold=self.default_threshold
            )
        return self._states[user_id]
    
    def set_threshold(self, user_id: int, threshold: int):
        """Установить порог соответствия"""
        state = self.get_user_state(user_id)
        state.threshold = threshold
    
    def get_threshold(self, user_id: int) -> int:
        """Получить порог соответствия"""
        return self.get_user_state(user_id).threshold
    
    def increment_search_count(self, user_id: int):
        """Увеличить счётчик поисков"""
        state = self.get_user_state(user_id)
        state.search_count += 1
    
    def get_user_count(self) -> int:
        """Получить количество активных пользователей"""
        return len(self._states)
