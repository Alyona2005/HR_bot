"""Движок поиска - основная бизнес-логика"""
import logging
from typing import List
import pandas as pd

from .models import SearchQuery, MatchResult, SearchResponse
from .state import StateManager
from .data.base import ResumeDataSource
from .ai.base import AIMatcher
from .ai.keyword import KeywordMatcher

logger = logging.getLogger(__name__)

class SearchEngine:
    """Основной движок поиска резюме."""
    
    def __init__(self, 
                 data_source: ResumeDataSource,
                 ai_matcher: AIMatcher,
                 default_threshold: int = 50,
                 ai_weight: float = 0.7,
                 experience_weight: float = 0.3):
        self.data_source = data_source
        self.ai_matcher = ai_matcher
        self.state_manager = StateManager(default_threshold)
        self.resumes_df: pd.DataFrame = None
        self.ai_weight = ai_weight
        self.experience_weight = experience_weight
        
        # Всегда создаём keyword matcher как запасной/дополнительный
        self.keyword_matcher = KeywordMatcher()
        
    def initialize(self):
        self.resumes_df = self.data_source.load_resumes()
        logger.info(f"Загружено {len(self.resumes_df)} резюме")
    
    def _quick_keyword_filter(self, query_spec: str) -> set:
        """Быстрый фильтр по ключевым словам специальности"""
        spec_keywords = query_spec.lower().split()
        matching_indices = set()
        main_keyword = spec_keywords[0] if spec_keywords else ""
        
        for idx, row in self.resumes_df.iterrows():
            title = row['title_lower']
            skills = row['skills_lower']
            
            # Проверяем главное слово в названии должности или навыках
            if main_keyword and (main_keyword in title or main_keyword in skills):
                matching_indices.add(idx)
            # Или хотя бы 50% слов из запроса
            elif spec_keywords:
                matches = sum(1 for kw in spec_keywords if kw in title or kw in skills)
                if matches / len(spec_keywords) >= 0.5:
                    matching_indices.add(idx)
        
        logger.debug(f"Keyword filter: {len(matching_indices)} из {len(self.resumes_df)} резюме")
        return matching_indices
    
    def _combine_scores(self, ai_scores: dict, keyword_scores: dict) -> dict:
        """
        Комбинирует оценки от AI и Keyword матчера.
        Если оба матчера дали оценку — берём среднее.
        Если только один — используем его оценку.
        """
        combined = {}
        all_indices = set(ai_scores.keys()) | set(keyword_scores.keys())
        
        for idx in all_indices:
            ai_score = ai_scores.get(idx, None)
            kw_score = keyword_scores.get(idx, None)
            
            if ai_score is not None and kw_score is not None:
                # Оба матчера дали оценку — берём среднее
                combined[idx] = int((ai_score + kw_score) / 2)
            elif ai_score is not None:
                # Только AI
                combined[idx] = ai_score
            elif kw_score is not None:
                # Только keyword
                combined[idx] = kw_score
        
        logger.debug(f"Combined scores: {len(combined)} резюме")
        return combined
    
    async def search(self, query: SearchQuery) -> SearchResponse:
        if self.resumes_df is None or self.resumes_df.empty:
            return SearchResponse(query=query)
        
        logger.info(f"Поиск: '{query.specialty}', навыки={query.skills}, опыт={query.experience_years} лет")
        
        # Шаг 0: Быстрый фильтр
        keyword_matches = self._quick_keyword_filter(query.specialty)
        
        if not keyword_matches:
            logger.info("Keyword filter: 0 совпадений, поиск по всей базе")
            filtered_df = self.resumes_df
        else:
            filtered_df = self.resumes_df.loc[list(keyword_matches)]
            logger.info(f"Keyword filter оставил {len(filtered_df)} резюме для оценки")
        
        # Шаг 1: Получаем оценки от AI
        ai_scores = await self.ai_matcher.match(
            query.specialty, query.skills, filtered_df
        )
        
        # Шаг 2: Получаем оценки от Keyword матчера
        keyword_scores = await self.keyword_matcher.match(
            query.specialty, query.skills, filtered_df
        )
        
        # Шаг 3: Комбинируем оценки
        combined_scores = self._combine_scores(ai_scores, keyword_scores)
        
        # Шаг 4: Комбинируем с опытом и фильтруем
        results = []
        for idx, row in filtered_df.iterrows():
            combined_score = combined_scores.get(idx, 0)
            
            if combined_score == 0:
                continue
            
            # Оценка опыта
            exp_resume = row.get('experience_years', 0)
            if query.experience_years > 0:
                exp_score = min(exp_resume / query.experience_years * 100, 100)
            else:
                exp_score = 100
            
            # Итоговый процент
            final_percent = int(round(
                combined_score * self.ai_weight + 
                exp_score * self.experience_weight
            ))
            final_percent = max(0, min(100, final_percent))
            
            if final_percent >= query.threshold:
                results.append(MatchResult.from_row(idx, row, final_percent))
        
        results.sort(key=lambda x: x.match_percent, reverse=True)
        
        logger.info(f"Найдено {len(results)} резюме (порог {query.threshold}%)")
        if results:
            logger.debug(f"Топ-3: {[(r.title, r.match_percent) for r in results[:3]]}")
        
        return SearchResponse(query=query, results=results)
    
    def set_user_threshold(self, user_id: int, threshold: int):
        self.state_manager.set_threshold(user_id, threshold)
    
    def get_user_threshold(self, user_id: int) -> int:
        return self.state_manager.get_threshold(user_id)
    
    def reload_data(self):
        self.initialize()
