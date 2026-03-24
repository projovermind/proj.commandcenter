#!/usr/bin/env python3
"""
키워드 기반 영상 프롬프트 생성기
대본 키워드 → Kling AI 프롬프트 자동 생성
"""

from typing import List, Dict
import re
import sys
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401  -- ensures Overmind src on path
from utils.prompt_loader import get_prompt, reload_prompts


class VideoPromptGenerator:
    """키워드 기반 영상 프롬프트 생성기"""

    def __init__(self):
        # LLM 클라이언트
        try:
            from utils.llm_client import call_llm, LLMModel
            self.call_llm = call_llm
            self.llm_model = LLMModel.FAST
            self.use_llm = True
        except Exception as e:
            print(f"LLM 클라이언트 로드 실패: {e}")
            self.use_llm = False
        
        # 문장 패턴 → 시각적 상황 매핑 (주식/시황/경제 영상 전용, 글자 절대 금지)
        self.patterns = {
            # === 주가/종목 패턴 ===
            r"주가.*폭등": "3D candlestick chart surging upward with bright green glow, dramatic upward momentum, cinematic lighting",
            r"주가.*폭락": "3D candlestick chart crashing downward with red glow trailing behind, shattered glass effect at bottom",
            r"주가.*급등": "green candlesticks climbing steeply on a holographic trading screen, energy particles rising",
            r"주가.*급락": "red candlesticks falling sharply, cracking the trading floor surface below",
            r"주가.*횡보": "flat candlestick chart moving sideways in a dimly lit trading room, stagnant atmosphere",
            r"금값.*치솟": "stack of gold bars growing taller on a vault floor, golden light intensifying with each bar added",
            r"미친.*날뛰": "candlestick chart whipsawing violently, green and red candles alternating rapidly, sparks flying",
            r"가격.*붕괴": "price bar shattering like glass falling from a skyscraper, debris scattering",

            # === 시황/매크로 패턴 ===
            r"금리.*인상": "massive central bank vault door closing tighter, pressure gauge needle climbing into red zone",
            r"금리.*인하": "central bank vault door opening wide, golden light flooding out, pressure gauge dropping to green",
            r"금리.*동결": "central bank building frozen in ice, clock hands stopped, everything still",
            r"인플레이션": "supermarket shelves where price tags keep flipping to higher amounts, shopping cart overflowing",
            r"디플레이션": "store with falling price tags drifting down like leaves, empty shopping carts lined up",
            r"CPI.*상승": "cost-of-living meter climbing with heat haze effect, household items getting more expensive visually",
            r"CPI.*하락": "cost-of-living meter cooling down with frost effect, prices settling",
            r"연준|FOMC": "imposing central bank building with massive pillars, dramatic spotlight from above",
            r"양적.*완화|QE": "central bank printing press running at full speed, currency flowing out like a river",
            r"양적.*긴축|QT": "central bank vacuum pulling currency back in, liquidity draining from the market floor",
            r"환율.*상승|원화.*약세|달러.*강세": "giant dollar coin growing larger while won coin shrinks beside it, seesaw tilting",
            r"환율.*하락|원화.*강세|달러.*약세": "won coin growing larger while dollar coin shrinks, seesaw tilting opposite direction",
            r"유가.*급등|유가.*상승": "oil barrels stacking higher on a derrick platform, black gold gushing upward",
            r"유가.*급락|유가.*하락": "oil barrels toppling over like dominoes, oil spilling across a refinery floor",
            r"국채.*금리": "government bond certificate glowing on a pedestal, yield gauge moving beside it",
            r"무역.*적자": "cargo ship leaving port fully loaded while returning ships arrive empty, imbalanced scale",
            r"무역.*흑자": "cargo ships arriving fully loaded at a bustling port, cranes working overtime",
            r"경기.*침체|리세션": "city skyline dimming progressively, factory smokestacks going silent one by one",
            r"경기.*회복": "city skyline lighting up building by building, factory smokestacks restarting with steam",
            r"고용.*증가|실업.*감소": "factory floor filling with workers arriving through the gate, production lines starting up",
            r"고용.*감소|실업.*증가": "factory floor emptying as workers leave through the gate, production lines shutting down",
            r"GDP.*성장": "national economy gauge climbing steadily, cityscape expanding in the background",
            r"GDP.*감소|GDP.*둔화": "national economy gauge declining, cityscape shrinking and dimming",

            # === 수급/공급망 패턴 ===
            r"독점.*공급": "single massive factory running at full capacity while surrounding smaller factories sit dark and idle",
            r"물량.*독점": "one giant cargo ship loading containers while other docks remain completely empty",
            r"수요.*폭발": "conveyor belt overwhelmed with orders piling up faster than production can handle",
            r"공급.*부족": "empty warehouse with bare shelves, delivery trucks waiting outside with nothing to load",
            r"공급.*과잉": "warehouse overflowing with stacked boxes spilling out the doors, trucks unable to unload",
            r"재고.*증가": "warehouse filling up with boxes stacking to the ceiling, forklift struggling to find space",
            r"재고.*감소": "warehouse shelves emptying rapidly, last few boxes being loaded onto trucks",

            # === 기업/실적 패턴 ===
            r"영업이익률.*진입": "factory profit gauge crossing a green threshold line, machinery glowing with efficiency",
            r"실적.*개선": "quarterly earnings bars growing taller each quarter on a holographic display",
            r"실적.*악화|실적.*부진": "quarterly earnings bars shrinking each quarter, red warning lights flashing",
            r"매출.*증가": "cash register ringing with coins and bills flowing in faster and faster",
            r"매출.*감소": "cash register slowing down, coins trickling to a stop",
            r"기술력.*부족": "factory with malfunctioning machines sparking and smoking, workers unable to fix them",
            r"기술.*뒤쳐": "two factories side by side — one sleek and automated, the other rusted and manual",
            r"경쟁사.*추격": "two factory buildings side by side, one rapidly growing taller to match the other",
            r"시장.*점유율.*확대": "territorial map where one color expands outward, pushing other colors to the edges",

            # === 밸류에이션 패턴 ===
            r"PER.*배": "valuation scale with weight on one side getting heavier, tilting dangerously",
            r"밸류에이션.*과열": "thermometer gauge in deep red zone, overheating with steam coming out the top",
            r"저평가": "hidden gem glowing faintly under a pile of rubble, waiting to be discovered",
            r"고평가": "inflated balloon floating high above a cityscape, stretched thin and about to pop",

            # === 투자 심리/시장 분위기 ===
            r"공포.*지수|VIX": "seismograph needle swinging wildly, cracks forming in the trading floor",
            r"탐욕.*지수": "golden bull statue charging forward on a trading floor, everything glowing bright",
            r"패닉.*셀|투매": "avalanche of red blocks tumbling down a cliff face, cascade effect",
            r"바닥.*다지": "foundation being laid brick by brick on solid ground, stabilizing structure",
            r"불.*마켓|강세장": "powerful bull charging through a stock exchange corridor, green energy trail",
            r"베어.*마켓|약세장": "large bear prowling through a dimming stock exchange, red shadows spreading",
            r"관망세": "empty trading floor with monitors on but no one trading, still atmosphere",

            # === 정책/규제 ===
            r"규제.*강화": "iron gate closing over a market entrance, security barriers going up",
            r"규제.*완화": "iron gate opening wide, barriers lifting, light flooding into the market",
            r"제재|관세": "customs barrier wall rising between two trading ports, cargo blocked",
            r"무역.*전쟁": "two massive cargo ports facing each other with barriers rising between them",

            # === 배당/주주환원 ===
            r"배당.*증가|배당.*인상": "golden coins flowing from a corporate building into investors hands below",
            r"자사주.*매입": "company building pulling its own shares back in like a magnet, shares floating inward",
            r"공매도": "short-seller parachuting down alongside a falling stock tower, riding the decline",
        }
        
        # 키워드 사전 (한국어 → 카테고리 매핑)
        self.keywords = {
            # 상승 키워드
            "치솟다": "상승", "치솟았습니다": "상승", "폭등하다": "상승",
            "폭등하고": "상승", "급등하다": "상승", "급등하고": "상승",
            "오르다": "상승", "상승하다": "상승", "날뛰다": "상승",
            "날뛰고": "상승", "폭등": "상승", "급등": "상승", "상승": "상승",
            "반등": "상승", "회복": "상승", "돌파": "상승", "신고가": "상승",
            "랠리": "상승", "강세": "상승",
            # 하락 키워드
            "폭락하다": "하락", "급락하다": "하락", "떨어지다": "하락",
            "하락하다": "하락", "곤두받치다": "하락", "폭락": "하락",
            "급락": "하락", "하락": "하락", "붕괴": "하락",
            "약세": "하락", "조정": "하락", "투매": "하락", "패닉": "하락",
            "저점": "하락", "신저가": "하락",
            # 시황/매크로 키워드
            "금리": "시황", "인플레이션": "시황", "디플레이션": "시황",
            "CPI": "시황", "PPI": "시황", "연준": "시황", "FOMC": "시황",
            "양적완화": "시황", "양적긴축": "시황", "QE": "시황", "QT": "시황",
            "환율": "시황", "달러": "시황", "원화": "시황", "엔화": "시황",
            "유가": "시황", "국채": "시황", "채권": "시황",
            "무역적자": "시황", "무역흑자": "시황", "관세": "시황",
            "경기침체": "시황", "리세션": "시황", "경기회복": "시황",
            "GDP": "시황", "고용": "시황", "실업": "시황", "비농업": "시황",
            "소비자심리": "시황", "제조업": "시황", "PMI": "시황",
            "VIX": "시황", "공포지수": "시황", "탐욕지수": "시황",
            "무역전쟁": "시황", "제재": "시황", "규제": "시황",
            "강세장": "시황", "약세장": "시황", "불마켓": "시황", "베어마켓": "시황",
            # 수급 키워드
            "수요": "수급", "공급": "수급", "부족": "수급",
            "과잉": "수급", "독점": "수급", "물량": "수급",
            "재고": "수급", "공급망": "수급", "병목": "수급",
            # 분석 키워드
            "밸류에이션": "분석", "PER": "분석", "영업이익": "분석",
            "실적": "분석", "영업이익률": "분석", "PBR": "분석",
            "ROE": "분석", "EPS": "분석", "저평가": "분석", "고평가": "분석",
            "목표주가": "분석", "컨센서스": "분석",
            # 기업 키워드
            "경쟁사": "기업", "기술력": "기업", "시장점유율": "기업",
            "매출": "기업", "성장률": "기업", "배당": "기업",
            "자사주": "기업", "공매도": "기업", "기관": "기업", "외국인": "기업",
        }

        # 프롬프트 템플릿 (주식/시황/경제 전용, 글자 절대 없음)
        self.templates = {
            "상승": [
                "3D candlestick chart surging upward with green glow, dramatic momentum, cinematic trading room backdrop, no text no letters no symbols",
                "Green candlesticks climbing steeply on a holographic trading screen, energy particles rising, dark trading floor, no text no letters",
                "Bull charging through a glowing stock exchange corridor, green energy trail behind, dramatic lighting, no text no letters no symbols",
            ],
            "하락": [
                "3D candlestick chart crashing downward with red glow, shattered floor effect, dark dramatic atmosphere, no text no letters no symbols",
                "Red candlesticks falling sharply cracking the trading floor surface, debris scattering, emergency lights, no text no letters",
                "Bear prowling through a dimming stock exchange, red shadows spreading across the floor, no text no letters no symbols",
            ],
            "시황": [
                "Central bank building with massive pillars, dramatic spotlight from above, pressure gauges on the facade, moody atmosphere, no text no letters no symbols",
                "Global trading floor with multiple holographic screens showing price movements as colored waves, blue and red energy flows, no text no letters no symbols",
                "Macro economy control room with analog gauges and dials moving, dramatic overhead lighting, industrial aesthetic, no text no letters no symbols",
            ],
            "수급": [
                "Massive factory conveyor belt with products flowing — one side overflowing, other side empty, dramatic imbalance visual, no text no letters no symbols",
                "Cargo port with giant ships — some fully loaded departing, others arriving empty, crane silhouettes against sunset, no text no letters no symbols",
            ],
            "기업": [
                "Corporate tower with floors lighting up or dimming to show performance, cityscape backdrop, cinematic, no text no letters no symbols",
                "Factory production line — machines running at full speed with sparks and energy, industrial atmosphere, no text no letters no symbols",
            ],
            "분석": [
                "3D holographic bar chart with glowing bars at different heights, floating in a dark analysis room, no text no letters no symbols",
                "Valuation scale with weighted sides tilting, one side heavy with gold the other light, dramatic balance visual, no text no letters no symbols",
            ],
        }
    
    def extract_keywords(self, text: str) -> List[str]:
        """텍스트에서 키워드 추출"""
        keywords = []
        
        for keyword_ko in self.keywords.keys():
            if keyword_ko in text:
                keywords.append(keyword_ko)
        
        return keywords
    
    def classify_category(self, keywords: List[str]) -> str:
        """키워드 기반 카테고리 분류 (우선순위: 시황 > 상승 > 하락 > 수급 > 분석 > 기업)"""

        priority = ["시황", "상승", "하락", "수급", "분석"]
        for target_cat in priority:
            for k in keywords:
                if self.keywords.get(k) == target_cat:
                    return target_cat

        return "기업"
    
    # 금융/시황/경제 영상 전용 시스템 프롬프트 (글자 완전 제거)
    VIDEO_PROMPT_SYSTEM = """You are a video prompt specialist for Korean stock market, macroeconomics, and financial news content.
Target audience: 40-60 year old Korean investors watching YouTube.

Convert Korean financial sentences into concrete English video scene descriptions.

=== ABSOLUTE RULES ===
1. ZERO TEXT IN VIDEO: No letters, numbers, labels, signs, tickers, watermarks, subtitles, captions, logos, or ANY readable characters. This includes English, Korean, Chinese, Japanese — NO written language of any kind. Charts must show ONLY colored bars/candles/lines with NO axis labels or numbers.
2. NO ABSTRACT METAPHORS: Do not use rockets, abstract shapes, or fantasy elements. Use REAL financial/economic environments.
3. 30-50 words maximum per prompt.
4. Output ONLY the English prompt. No explanation.

=== SCENE ENVIRONMENTS (use these) ===
- Stock market: trading floors, candlestick charts (no text), ticker boards (showing only colored lights, no text), bull/bear statues
- Central bank/monetary policy: vault doors, pressure gauges, central bank buildings with pillars
- Economy/GDP: city skylines lighting up or dimming, factory smokestacks, cargo ports, construction cranes
- Inflation/prices: supermarket shelves, price tags flipping (no readable numbers), shopping carts
- Currency/forex: giant coins (dollar, won, euro) on seesaws or scales, no text on coins just symbols
- Commodities: oil derricks, gold vault, copper wires, grain silos
- Supply chain: conveyor belts, warehouses, cargo ships, container ports
- Corporate: factory floors, corporate towers, production lines

=== VISUAL STYLE ===
- 3D cinematic render, dramatic lighting, rich color palette
- Front-facing view, static camera
- Green = positive/up, Red = negative/down
- Physical/tangible objects — nothing abstract
- ALWAYS end with: cinematic lighting, no text no letters no symbols

=== EXAMPLES ===
Input: "금리를 인상했습니다"
Output: "Massive central bank vault door slowly closing shut, pressure gauge needle climbing into the red zone, golden light dimming as the door seals, imposing marble pillars in background, cinematic lighting, no text no letters no symbols"

Input: "반도체 수요가 폭발하고 있습니다"
Output: "Factory conveyor belt overwhelmed with glowing microchips piling up faster than robotic arms can process, emergency amber lights flashing, warehouse overflowing in background, cinematic lighting, no text no letters no symbols"

Input: "환율이 급등하고 있습니다"
Output: "Giant golden dollar coin growing larger on a seesaw while silver won coin on the other side rises into the air, trading floor backdrop with colored lights, cinematic lighting, no text no letters no symbols"

Input: "시장이 공포에 빠졌습니다"
Output: "Dark stormy trading floor with red emergency lights pulsing, empty trading desks, massive bear shadow looming over the room, papers scattered on the floor, cinematic lighting, no text no letters no symbols"

Input: "실적이 크게 개선되었습니다"
Output: "Corporate tower floors lighting up one by one from bottom to top, each floor glowing brighter green, city skyline celebrating in the background, cinematic lighting, no text no letters no symbols"
"""

    def generate_prompt(self, text: str) -> str:
        """텍스트 → 영상 프롬프트 생성 (LLM 기반, 금융/시황 특화)"""

        if self.use_llm:
            try:
                response = self.call_llm(
                    user_prompt=text,
                    system=self.VIDEO_PROMPT_SYSTEM,
                    model=self.llm_model
                )

                return response.strip()

            except Exception as e:
                print(f"⚠️ LLM 호출 실패: {e}")
                # Fallback: 패턴 매칭
                return self._fallback_prompt(text)
        else:
            return self._fallback_prompt(text)

    def _fallback_prompt(self, text: str) -> str:
        """LLM 실패 시 패턴 매칭 폴백"""
        for pattern, prompt in self.patterns.items():
            if re.search(pattern, text):
                return prompt + ", cinematic lighting, no text no letters no symbols"

        keywords = self.extract_keywords(text)
        category = self.classify_category(keywords)
        templates = self.templates.get(category, self.templates["시황"])
        import random
        return random.choice(templates)
    
    def generate_prompts_from_script(self, script: str, classify_media: bool = False) -> List[Dict[str, str]]:
        """
        대본 → 분절별 프롬프트 리스트

        classify_media=True이면 미디어 소스 분류기를 사용하여
        ai_video/stock_photo/news_article 타입을 구분.
        ai_video만 프롬프트 생성, 나머지는 검색 쿼리 반환.
        """

        # 분절 분리 (간단히 문장 단위)
        sentences = [s.strip() for s in re.split(r'[.!?]\s+', script) if s.strip()]

        if not sentences:
            return []

        # 미디어 소스 분류 사용
        if classify_media:
            from addons.youtube.media_source_classifier import MediaSourceClassifier
            classifier = MediaSourceClassifier()
            classifications = classifier.classify_segments(sentences)
        else:
            classifications = [
                {"index": i + 1, "text": s, "media_type": "ai_video", "query": None}
                for i, s in enumerate(sentences)
            ]

        prompts = []
        for cls in classifications:
            entry = {
                "segment": cls["index"],
                "text": cls["text"],
                "media_type": cls["media_type"],
            }

            if cls["media_type"] == "ai_video":
                entry["prompt"] = self.generate_prompt(cls["text"])
            elif cls["media_type"] == "stock_photo":
                entry["prompt"] = None
                entry["search_query"] = cls["query"]
                entry["search_type"] = "image"
            elif cls["media_type"] == "news_article":
                entry["prompt"] = None
                entry["search_query"] = cls["query"]
                entry["search_type"] = "naver_news"

            prompts.append(entry)

        return prompts


if __name__ == "__main__":
    # 테스트
    generator = VideoPromptGenerator()
    
    test_cases = [
        "금값이 치솟았습니다",
        "하이닉스 주가가 폭등하고 있습니다",
        "HBM 수요가 폭발하고 있는데 공급이 부족합니다",
        "PER이 20배를 넘었습니다"
    ]
    
    print("=== 키워드 기반 프롬프트 생성 테스트 ===\n")
    
    for test in test_cases:
        prompt = generator.generate_prompt(test)
        keywords = generator.extract_keywords(test)
        category = generator.classify_category(keywords)
        
        print(f"입력: {test}")
        print(f"키워드: {keywords}")
        print(f"카테고리: {category}")
        print(f"프롬프트: {prompt}")
        print()
