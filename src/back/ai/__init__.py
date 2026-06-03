"""Пакет AI-сервисов для семантического сравнения"""
from .base import AIMatcher
from .gigachat import GigaChatMatcher
from .keyword import KeywordMatcher

__all__ = ['AIMatcher', 'GigaChatMatcher', 'KeywordMatcher']
