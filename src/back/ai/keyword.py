"""Реализация матчера по ключевым словам"""
import logging
from typing import List, Dict
import pandas as pd
from .base import AIMatcher

logger = logging.getLogger(__name__)

class KeywordMatcher(AIMatcher):
    """Точный мэтчинг по ключевым словам."""
    
    async def match(self, query_spec: str, query_skills: List[str],
                    resumes_batch: pd.DataFrame) -> Dict[int, int]:
        """
        Оценка по ключевым словам.
        Профессия должна совпадать (ключевые слова в названии).
        Процент = (найденные навыки / всего навыков) * 100.
        """
        spec_keywords = query_spec.lower().split()
        result = {}
        
        for idx, row in resumes_batch.iterrows():
            title = row['title_lower']
            skills = row['skills_lower']
            
            # Проверка профессии: главное слово должно быть в названии
            main_keyword = spec_keywords[0] if spec_keywords else ""
            
            if not main_keyword:
                profession_match = True  # Если специальность не указана — пропускаем все
            else:
                # Проверяем точное совпадение или частичное (корень слова)
                profession_match = main_keyword in title
                if not profession_match and len(main_keyword) >= 4:
                    root = main_keyword[:min(5, len(main_keyword))]
                    profession_match = root in title
            
            if not profession_match:
                result[idx] = 0
                continue
            
            # Профессия совпала — считаем навыки
            if not query_skills:
                result[idx] = 100  # Нет требований к навыкам — 100%
                continue
            
            found = 0
            for skill in query_skills:
                skill_lower = skill.lower().strip()
                if skill_lower in skills:
                    found += 1
            
            score = int((found / len(query_skills)) * 100)
            result[idx] = max(0, min(100, score))
        
        logger.debug(f"KeywordMatcher: {sum(1 for s in result.values() if s > 0)} резюме с score > 0")
        return result
