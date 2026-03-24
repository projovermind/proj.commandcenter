"""
Kling Video Prompt Generator
카테고리 분류, 감정 분석, LLM/규칙 기반 프롬프트 생성
"""

import re
import json
import asyncio
from typing import List

from .character_manager import CharacterManager

# LLM import (선택적)
try:
    from utils.llm_client import call_llm, LLMModel
    LLM_AVAILABLE = True
except Exception as e:
    print(f"LLM 없이 규칙 기반만 사용합니다: {e}")
    LLM_AVAILABLE = False
    call_llm = None
    LLMModel = None

from utils.prompt_loader import get_prompt

# 카테고리 키워드
CATEGORY_KEYWORDS = {
    "STOCK": ["주가", "급등", "폭락", "하이닉스", "삼성전자", "애플", "테슬라", "PER", "PBR"],
    "SECTOR": ["반도체", "AI", "금융", "헬스케어", "에너지", "전기차", "산업"],
    "MACRO": ["GDP", "인플레이션", "금리", "실업률", "소비자신뢰", "경제성장"],
    "GEOPOLITICS": ["전쟁", "무역전쟁", "제재", "선거", "국제관계", "분쟁"],
    "REGULATION": ["반독점", "규제", "세금", "법안", "프라이버시", "소송"],
    "SENTIMENT": ["공포", "탐욕", "버블", "크래시", "FOMO", "심리"],
    "STRATEGY": ["밸류에이션", "기술적분석", "리스크", "분산투자", "타이밍"],
    "COMMODITY": ["원유", "금", "곡물", "원자재", "가스", "구리"],
    "CRYPTO": ["비트코인", "이더리움", "암호화폐", "코인", "블록체인"],
    "REAL_ESTATE": ["주택", "오피스", "REITs", "부동산", "임대"]
}


class KlingPromptGenerator:
    def __init__(self, character_manager: CharacterManager = None):
        self.characters = character_manager or CharacterManager()

    def classify_segment(self, text: str) -> List[str]:
        """분절 분류"""
        categories = []
        for category, keywords in CATEGORY_KEYWORDS.items():
            if any(kw in text for kw in keywords):
                categories.append(category)
        return categories if categories else ["GENERAL"]

    def extract_main_object(self, text: str, categories: List[str]) -> str:
        """메인 오브젝트 추출 (캐릭터 DB 우선)"""
        # 1. 캐릭터 DB 확인 (우선순위)
        for char_name, char_data in self.characters.get_all().items():
            if char_name in text:
                return char_data.get("description", char_name)

        # 2. 종목
        stocks = ["하이닉스", "삼성전자", "애플", "테슬라", "구글", "아마존"]
        for stock in stocks:
            if stock in text:
                return f"{stock} headquarters"

        # 3. 제품/지표
        if "HBM" in text or "메모리" in text:
            return "HBM memory module"
        if "인플레이션" in text or "금리" in text:
            return "economic dashboard"
        if "전쟁" in text:
            return "world conflict map"
        if "규제" in text:
            return "regulatory building"

        # 4. 기본
        if "STOCK" in categories:
            return "stock market headquarters"
        return "financial scene"

    def analyze_emotion(self, text: str) -> str:
        """감정 분석 (강화된 키워드)"""
        positive_words = [
            "급등", "상승", "폭등", "최고", "성공", "독점", "우위",
            "미친 듯이", "폭발", "기록", "달성", "승리", "호재",
            "상승세", "급증", "확대", "성장", "개선", "회복"
        ]

        negative_words = [
            "폭락", "하락", "위기", "실패", "부족", "위험",
            "급락", "충격", "타격", "손실", "악화", "우려",
            "하락세", "감소", "축소", "둔화", "압박", "폭락"
        ]

        if any(word in text for word in positive_words):
            return "celebration"
        if any(word in text for word in negative_words):
            return "warning"
        return "neutral"

    def select_view_type(self, categories: List[str], emotion: str) -> str:
        """상황에 따른 뷰 타입 선택"""
        outdoor_keywords = ["STOCK", "SECTOR", "GEOPOLITICS", "COMMODITY", "CRYPTO"]
        indoor_keywords = ["MACRO", "REGULATION", "STRATEGY", "SENTIMENT"]

        if any(cat in outdoor_keywords for cat in categories):
            if emotion == "celebration":
                return "Terran prosperous expansion zone with golden lights"
            elif emotion == "warning":
                return "Terran strategic outpost on high alert"
            else:
                return "Terran data monitoring facility exterior"

        elif any(cat in indoor_keywords for cat in categories):
            if emotion == "celebration":
                return "Terran command center celebration mode"
            elif emotion == "warning":
                return "Terran war room alert status"
            else:
                return "Terran tactical facility"

        return "Terran base facility"

    def create_prompt_with_llm(self, segment: str) -> str:
        """GLM-5로 프롬프트 생성 (실패 시 규칙 기반 fallback)"""
        try:
            from utils.llm_client import call_llm, LLMModel

            system_prompt = get_prompt("kling_video", "starcraft_terran_system")

            response = call_llm(
                user_prompt=f"텍스트: {segment}\n\nJSON으로만 답변:",
                system=system_prompt,
                model=LLMModel.FAST
            )

            json_match = re.search(r'\{[^}]+\}', response)
            if json_match:
                result = json.loads(json_match.group())
                return result.get("prompt", self.create_prompt_fallback(segment))
            else:
                print(f"⚠️ JSON 파싱 실패: {response[:50]}")
                return self.create_prompt_fallback(segment)

        except Exception as e:
            print(f"⚠️ GLM-5 실패, 규칙 기반 사용: {e}")
            return self.create_prompt_fallback(segment)

    def create_prompt_fallback(self, segment: str) -> str:
        """규칙 기반 프롬프트 생성 (백업)"""
        categories = self.classify_segment(segment)
        main_object = self.extract_main_object(segment, categories)
        emotion = self.analyze_emotion(segment)

        base = "StarCraft Remastered gameplay screenshot"

        object_details = {
            "HBM memory module": "massive HBM memory chip in foreground with pulsing emerald energy",
            "AI chip": "advanced AI processor chip in foreground with holographic data",
            "technology product": "Terran Factory producing advanced technology in foreground",
            "economic dashboard": "strategic command display in foreground with holographic market data",
            "stock market headquarters": "Terran Command Center in foreground with neon market lights",
            "financial data": "economic data center in foreground with financial metrics",
            "government building": "Terran government headquarters in foreground with authority symbols",
            "regulatory building": "military headquarters in foreground with policy indicators",
            "policy document": "Terran administrative center in foreground with regulation data",
            "social trend": "Terran civilian center in foreground with population data",
            "demographic data": "Terran city overview in foreground with social metrics",
            "society": "Terran community center in foreground with social indicators"
        }
        foreground = object_details.get(main_object, f"{main_object} in foreground as absolute hero unit")

        if emotion == "celebration":
            background = "explosive vertical stock graph rocketing upward in background tactical display"
            trajectory = "insane meteoric rise trajectory"
        elif emotion == "warning":
            background = "crashing downward stock graph in background alert display"
            trajectory = "steep crisis decline trajectory"
        else:
            background = "stable horizontal data flow in background display"
            trajectory = "informational trend lines"

        terran_base = "Terran base facility view"
        ui = "clean minimal game UI"
        hero = f"{main_object} as absolute hero unit"
        camera = "sharp isometric game camera"
        aesthetic = "pure StarCraft gameplay aesthetic"

        prompt = f"{base}, {foreground}, {background}, {trajectory}, {terran_base}, {ui}, {hero}, {camera}, no text or UI clutter, {aesthetic}"
        return prompt

    async def create_prompt_with_llm_async(self, segment: str, semaphore: asyncio.Semaphore) -> str:
        """비동기 프롬프트 생성 (세마포어로 동시성 제어)"""
        async with semaphore:
            system_prompt = get_prompt("kling_video", "isometric_system")
            user_prompt = get_prompt("kling_video", "isometric_user").format(segment=segment)

            try:
                loop = asyncio.get_event_loop()
                response = await loop.run_in_executor(
                    None,
                    lambda: call_llm(user_prompt=user_prompt, system=system_prompt, model=LLMModel.FAST, max_tokens=2048)
                )

                if not response or "Rate Limit" in response or len(response) < 20:
                    print(f"⚠️ LLM 프롬프트 생성 실패, 규칙 기반으로 대체")
                    return self.create_prompt_fallback(segment)

                prompt = response.strip()
                if prompt.startswith('"') and prompt.endswith('"'):
                    prompt = prompt[1:-1]
                if prompt.startswith("'") and prompt.endswith("'"):
                    prompt = prompt[1:-1]

                return prompt

            except Exception as e:
                print(f"❌ LLM 프롬프트 생성 실패: {e}")
                return self.create_prompt_fallback(segment)
