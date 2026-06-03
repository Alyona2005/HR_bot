"""Модели данных для бизнес-логики"""
from dataclasses import dataclass, field
from typing import List
import pandas as pd

@dataclass
class SearchQuery:
    """Параметры поискового запроса"""
    specialty: str
    skills: List[str]
    experience_years: float
    threshold: int = 50
    
    def __str__(self) -> str:
        return (f"SearchQuery(specialty='{self.specialty}', "
                f"skills={self.skills}, "
                f"experience={self.experience_years} years, "
                f"threshold={self.threshold}%)")

@dataclass
class MatchResult:
    """Результат сопоставления одного резюме"""
    resume_id: int
    title: str
    skills: str
    experience: float
    match_percent: int
    url: str
    
    @classmethod
    def from_row(cls, idx: int, row: pd.Series, percent: int) -> 'MatchResult':
        """Создать MatchResult из строки DataFrame"""
        return cls(
            resume_id=idx,
            title=row.get('title', 'Без названия'),
            skills=row.get('skills_str', 'Навыки не указаны'),
            experience=row.get('experience_years', 0),
            match_percent=percent,
            url=row.get('url', '#')
        )

@dataclass
class SearchResponse:
    """Ответ на поисковый запрос"""
    query: SearchQuery
    results: List[MatchResult] = field(default_factory=list)
    
    @property
    def top_results(self, n: int = 5) -> List[MatchResult]:
        """Получить топ-N результатов (уже отсортированы)"""
        return self.results[:n]
    
    @property
    def is_empty(self) -> bool:
        """Проверить, есть ли результаты"""
        return len(self.results) == 0
    
    @property
    def total_count(self) -> int:
        """Общее количество найденных результатов"""
        return len(self.results)
