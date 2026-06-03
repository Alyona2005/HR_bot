"""Загрузка резюме из CSV файла"""
import os
import pandas as pd
import logging
from .base import ResumeDataSource

logger = logging.getLogger(__name__)

class CSVDataSource(ResumeDataSource):
    """
    Загрузка резюме из CSV файла.
    
    Ожидаемая структура CSV:
    - title: название должности
    - skills_str: навыки через запятую
    - experience_years: опыт в годах
    - url: ссылка на резюме
    """
    
    def __init__(self, file_path: str = "resumes.csv"):
        """
        Args:
            file_path: Путь к CSV файлу с резюме
        """
        self.file_path = file_path
    
    def load_resumes(self) -> pd.DataFrame:
        """Загрузить резюме из CSV файла"""
        if not os.path.exists(self.file_path):
            raise FileNotFoundError(
                f"Файл с резюме не найден: {self.file_path}\n"
                f"Убедитесь, что файл существует в указанном пути."
            )
        
        try:
            # Загружаем CSV
            df = pd.read_csv(self.file_path)
            
            # Проверяем обязательные колонки
            required_columns = ['title', 'skills_str', 'experience_years', 'url']
            missing = [col for col in required_columns if col not in df.columns]
            
            if missing:
                logger.warning(
                    f"В CSV отсутствуют колонки: {missing}. "
                    f"Будут использованы значения по умолчанию."
                )
            
            # Добавляем колонки для поиска в нижнем регистре
            df['title_lower'] = df['title'].str.lower()
            df['skills_lower'] = df['skills_str'].fillna('').str.lower()
            
            # Заполняем пропущенные значения
            if 'experience_years' not in df.columns:
                df['experience_years'] = 0
            if 'url' not in df.columns:
                df['url'] = '#'
            
            logger.info(f"Успешно загружено {len(df)} резюме из {self.file_path}")
            return df
            
        except Exception as e:
            logger.error(f"Ошибка при чтении CSV файла: {e}")
            raise
    
    def __repr__(self) -> str:
        return f"CSVDataSource(file_path='{self.file_path}')"
