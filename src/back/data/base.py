"""Базовый интерфейс для источников данных резюме"""
from abc import ABC, abstractmethod
import pandas as pd

class ResumeDataSource(ABC):
    """
    Абстрактный источник данных резюме.
    
    Все реализации должны возвращать DataFrame с колонками:
    - title: название должности
    - skills_str: строка с навыками
    - experience_years: опыт работы в годах (float)
    - url: ссылка на резюме
    - title_lower: название в нижнем регистре (для поиска)
    - skills_lower: навыки в нижнем регистре (для поиска)
    """
    
    @abstractmethod
    def load_resumes(self) -> pd.DataFrame:
        """
        Загрузить все резюме из источника.
        
        Returns:
            DataFrame с резюме
            
        Raises:
            FileNotFoundError: если источник данных недоступен
            Exception: при других ошибках загрузки
        """
        pass
