"""Пакет бизнес-логики"""
from .engine import SearchEngine
from .models import SearchQuery, MatchResult, SearchResponse
from .state import StateManager, UserState

__all__ = [
    'SearchEngine', 
    'SearchQuery', 
    'MatchResult', 
    'SearchResponse',
    'StateManager', 
    'UserState'
]
