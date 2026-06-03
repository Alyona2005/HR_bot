"""Пакет источников данных"""
from .base import ResumeDataSource
from .csv_source import CSVDataSource

__all__ = ['ResumeDataSource', 'CSVDataSource']
