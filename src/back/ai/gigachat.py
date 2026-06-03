"""Реализация AI матчера через GigaChat API"""
import asyncio
import json
import logging
import re
import os
from typing import List, Dict, Optional
import pandas as pd
from gigachat import GigaChat
from .base import AIMatcher

logger = logging.getLogger(__name__)

class GigaChatMatcher(AIMatcher):
    """Семантическое сравнение через GigaChat."""
    
    def __init__(self, credentials: str, proxy: Optional[str] = None):
        if proxy is None:
            # Удаляем прокси из переменных окружения
            for env_var in ['HTTP_PROXY', 'HTTPS_PROXY', 'http_proxy', 'https_proxy',
                           'ALL_PROXY', 'all_proxy', 'REQUESTS_CA_BUNDLE']:
                os.environ.pop(env_var, None)
            logger.info("GigaChat: прокси отключён (системные настройки очищены)")
        else:
            # Если прокси socks4 — меняем на socks5
            if proxy.startswith("socks4://"):
                proxy = proxy.replace("socks4://", "socks5://")
                logger.info(f"Прокси изменён с socks4 на socks5: {proxy}")
            
            os.environ['HTTP_PROXY'] = proxy
            os.environ['HTTPS_PROXY'] = proxy
            logger.info(f"GigaChat будет использовать прокси: {proxy}")
        self.giga = GigaChat(credentials=credentials, verify_ssl_certs=False)
        logger.info("GigaChatMatcher успешно инициализирован")
    
    def _extract_json_array(self, raw: str) -> str:
        """Извлекает JSON массив из ответа AI, убирая markdown и лишний текст"""
        # Убираем markdown-обёртку
        raw = re.sub(r'```json\s*', '', raw)
        raw = re.sub(r'```\s*', '', raw)
        
        # Находим первый '[' и последний ']'
        start = raw.find('[')
        end = raw.rfind(']')
        
        if start == -1 or end == -1:
            raise ValueError("JSON массив не найден")
        
        json_str = raw[start:end + 1]
        
        # Убираем текст между '[' и первым '{'
        brace_start = json_str.find('{')
        if brace_start != -1 and brace_start < json_str.find(']'):
            json_str = '[' + json_str[brace_start:]
        
        return json_str

    def _fix_broken_json(self, json_str: str) -> str:
        """Исправляет типичные ошибки в JSON от AI"""
        # Убираем BOM
        json_str = json_str.replace('\ufeff', '')
        
        # Убираем markdown
        json_str = re.sub(r'```json\s*', '', json_str)
        json_str = re.sub(r'```\s*', '', json_str)
        
        # Исправляем ключи без кавычек
        json_str = re.sub(r'(?<!")(\w+)(\s*:)', r'"\1"\2', json_str)
        
        # Убираем trailing commas перед } или ]
        json_str = re.sub(r',\s*}', '}', json_str)
        json_str = re.sub(r',\s*]', ']', json_str)
        
        # Склеиваем разорванные объекты: } \n { → },{
        json_str = re.sub(r'\}\s*\n\s*\{', '},{', json_str)
        
        # Если JSON оборван — находим последнюю валидную запись
        # Ищем последний полный объект {...} и обрезаем после него
        if not json_str.endswith(']'):
            # Находим последнюю закрывающую скобку объекта
            last_complete = json_str.rfind('"}')
            if last_complete == -1:
                last_complete = json_str.rfind('}')
            
            if last_complete != -1:
                # Проверяем, есть ли перед этим "id"
                json_str = json_str[:last_complete + 1] + ']'
                logger.debug(f"JSON был оборван, обрезан до последнего полного объекта")
        
        return json_str

    def _parse_ai_response(self, raw: str, resumes_count: int) -> Dict[int, int]:
        """Парсит ответ AI всеми доступными способами"""
        
        # Попытка 1: Извлекаем чистый JSON и парсим
        try:
            json_str = self._extract_json_array(raw)
            data = json.loads(json_str)
            logger.debug(f"JSON распаршен ({len(data)} записей)")
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Ошибка парсинга JSON: {e}")
            
            # Попытка 2: Чистим и парсим
            try:
                json_str = self._extract_json_array(raw)
                fixed = self._fix_broken_json(json_str)
                data = json.loads(fixed)
                logger.debug(f"JSON после очистки ({len(data)} записей)")
            except (json.JSONDecodeError, ValueError) as e2:
                logger.warning(f"Ошибка после очистки: {e2}")
                
                # Попытка 3: Regex
                pattern = r'"id"\s*:\s*(\d+).*?(?:"score"|score)\s*:\s*(\d+)'
                matches = re.findall(pattern, raw, re.DOTALL | re.IGNORECASE)
                
                if not matches:
                    pattern = r'(?:"score"|score)\s*:\s*(\d+).*?"id"\s*:\s*(\d+)'
                    matches = re.findall(pattern, raw, re.DOTALL | re.IGNORECASE)
                
                if matches:
                    data = [{"id": int(m[0]), "score": int(m[1])} for m in matches]
                    logger.debug(f"Извлечено {len(data)} записей через regex")
                else:
                    logger.error("Все способы парсинга провалились")
                    logger.debug(f"Сырой ответ:\n{raw[:500]}")
                    return {idx: 0 for idx in range(resumes_count)}
        
        # Преобразуем список в словарь
        if isinstance(data, list):
            result = {}
            for item in data:
                idx = item.get('id')
                score = item.get('score', 0)
                if isinstance(score, (int, float)):
                    score = max(0, min(100, int(score)))
                if idx is not None:
                    result[idx] = score
        else:
            result = data
        
        positive = {k: v for k, v in result.items() if v > 0}
        logger.info(f"GigaChat: {len(positive)} резюме с score > 0 из {len(result)}")
        return result
    
    async def match(self, query_spec: str, query_skills: List[str], 
                resumes_batch: pd.DataFrame) -> Dict[int, int]:
        """Оценить резюме через GigaChat API"""
        
        resumes_list = []
        for idx, row in resumes_batch.iterrows():
            title = row.get('title', 'Без названия')
            skills = row.get('skills_str', 'Навыки не указаны')
            experience = row.get('experience_years', 0)
            resumes_list.append(
                f"ID:{idx} | {title} | Опыт:{experience:.1f}л | Навыки:{skills}"
            )
        
        skills_text = ', '.join(query_skills) if query_skills else 'не указаны'
        
        prompt = f"""Ты — строгий HR-эксперт. Оцени каждое резюме для вакансии "{query_spec}".

    ТРЕБУЕМЫЕ НАВЫКИ: {skills_text}

    КРИТИЧЕСКОЕ ПРАВИЛО: 
    Если должность в резюме НЕ СОВПАДАЕТ с вакансией — итоговая оценка ВСЕГДА 0, 
    даже если есть совпадения по навыкам!
    Например: вакансия "стриптизёр" + навык "SQL" → резюме "Python разработчик" со знанием SQL = 0 баллов!

    ИТОГОВАЯ ОЦЕНКА (0-100) = ОЦЕНКА ДОЛЖНОСТИ (0-60) + ОЦЕНКА НАВЫКОВ (0-40) - ШТРАФЫ

    Оценка ДОЛЖНОСТИ (0-60):
    - 60: точное совпадение профессии
    - 50: почти совпадение (например, "Python разработчик" vs "Программист Python")
    - 40: близкая профессия (например, "Python разработчик" vs "Backend разработчик")
    - 30: смежная профессия
    - 10-20: отдалённо связано
    - 0: профессии из разных сфер (разработчик vs стриптизёр, психолог vs водитель)

    Оценка НАВЫКОВ (0-40):
    - 40: все требуемые навыки найдены
    - пропорционально меньше, если найдена часть
    - 0: ни одного навыка

    ШТРАФЫ:
    - Минус 15: профессии из разных сфер

    ПРИМЕРЫ:
    1. Вакансия "стриптизёр", навыки: "60 кг, грация, SQL"
    Резюме: "Python разработчик", навыки: "Python, Django, SQL"
    → Должность: 0 (разработчик != стриптизёр), Навыки: 13 (1 из 3 = SQL), Штраф: -15
    → ИТОГ: 0 + 13 - 15 = 0 (меньше 0 → 0)

    2. Вакансия "Python разработчик", навыки: "Python, SQL, Docker"
    Резюме: "Python разработчик", навыки: "Python, Django, SQL, Docker"
    → Должность: 60, Навыки: 40 (все 3 найдены), ИТОГ: 100

    3. Вакансия "психолог", навыки: "консультирование"
    Резюме: "Программист", навыки: "Python, SQL"
    → Должность: 0 (разные сферы), Навыки: 0, Штраф: -15, ИТОГ: 0

    Верни ТОЛЬКО JSON: [{{"id": N, "score": N}}]

    Резюме:
    {chr(10).join(resumes_list)}"""
        
        try:
            response = await asyncio.to_thread(self.giga.chat, prompt)
            raw = response.choices[0].message.content
            logger.debug(f"Ответ AI (первые 300 символов): {raw[:300]}")
            return self._parse_ai_response(raw, len(resumes_batch))
        except Exception as e:
            logger.error(f"Ошибка GigaChat: {e}")
            return {idx: 0 for idx in resumes_batch.index}
