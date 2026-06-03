"""Базовый интерфейс для AI матчеров"""
from abc import ABC, abstractmethod
from typing import List, Dict
import pandas as pd

class AIMatcher(ABC):
    """
    Абстрактный интерфейс для семантического сравнения резюме.
    
    Все реализации должны возвращать словарь:
    {id_резюме: процент_соответствия (0-100)}
    """
    
    @abstractmethod
    async def match(self, 
                    query_spec: str, 
                    query_skills: List[str], 
                    resumes_batch: pd.DataFrame) -> Dict[int, int]:
        """
        Оценить релевантность резюме поисковому запросу.
        
        Args:
            query_spec: Специальность (например, "Python разработчик")
            query_skills: Список требуемых навыков
            resumes_batch: DataFrame с резюме для оценки
            
        Returns:
            Словарь {id_резюме: процент_соответствия (0-100)}
        """
        pass
