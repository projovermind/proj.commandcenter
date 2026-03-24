#!/usr/bin/env python3
"""
미디어 소스 분류기
각 대본 분절을 ai_video / stock_photo / news_article 타입으로 분류

사용:
    classifier = MediaSourceClassifier()
    results = classifier.classify_script(script_text)
    # [{"segment": 1, "text": "...", "media_type": "ai_video", "query": None}, ...]
"""

import re
import sys
import json
from typing import List, Dict, Optional
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401  -- ensures Overmind src on path


class MediaSourceClassifier:
    """대본 분절별 미디어 소스 타입 분류기"""

    # 사진으로 충분한 키워드 (구체적 사물/원자재/장소)
    # 2글자 이하 키워드는 _match_photo_keyword()에서 단어 경계 체크
    PHOTO_KEYWORDS = [
        # 원자재/상품 (짧은 단어는 "금값", "금리" 등과 구분 필요)
        "구리", "금값", "금 가격", "은 가격", "리튬", "니켈", "알루미늄", "철광석",
        "원유", "천연가스", "석탄", "우라늄", "팔라듐", "백금", "아연", "주석", "코발트",
        # 농산물
        "옥수수", "대두", "커피", "설탕", "면화",
        # 시설/장소
        "공장", "광산", "제련소", "정유소", "발전소", "항만", "조선소",
        "반도체 공장", "파운드리", "데이터센터",
        # 제품/실물
        "반도체", "칩", "웨이퍼", "배터리", "태양광 패널", "풍력 터빈",
        "전기차", "자동차", "스마트폰", "서버", "GPU",
    ]

    # 뉴스 기사가 더 적합한 키워드 (이벤트/정책/인물 발언)
    NEWS_KEYWORDS = [
        # 정책/규제 이벤트
        "발표했", "선언했", "서명했", "승인했", "통과시켰", "발효",
        "합의했", "체결했", "제재를", "관세를", "규제를",
        # 인물 발언/행동
        "밝혔", "언급했", "경고했", "전망했", "강조했", "지적했",
        "인터뷰에서", "기자회견", "연설에서", "성명을",
        # 기업 이벤트
        "인수했", "합병", "상장", "IPO", "파산", "부도",
        "리콜", "소송", "판결",
        # 구체적 수치/날짜 언급
        "작년", "올해", "지난달", "이번 분기", "전년 대비",
    ]

    def __init__(self):
        try:
            from utils.llm_client import call_llm, LLMModel
            self.call_llm = call_llm
            self.llm_model = LLMModel.FAST
            self.use_llm = True
        except Exception as e:
            print(f"LLM 클라이언트 로드 실패: {e}")
            self.use_llm = False

    CLASSIFIER_SYSTEM = """You are a media source classifier for Korean financial/economic video production.

For each text segment, decide the best visual media type:

1. "ai_video" — Abstract financial concepts, market movements, emotions, trends.
   Best for: 주가 움직임, 시장 심리, 추상적 경제 개념, 드라마틱한 장면
   Examples: "주가가 폭등했습니다", "시장이 공포에 빠졌습니다", "금리를 인상했습니다"

2. "stock_photo" — Concrete physical objects, commodities, facilities, products.
   Best for: 실물 사진으로 충분한 것 (구리, 금, 공장, 반도체 칩, 광산 등)
   Examples: "구리 가격이 올랐습니다" → photo of copper, "반도체 공장을 증설합니다" → photo of fab
   Return a Korean search query for finding the photo.

3. "news_article" — Specific events, announcements, quotes, policy decisions.
   Best for: 특정 인물 발언, 정책 발표, 기업 이벤트, 구체적 사건
   Examples: "트럼프가 관세를 발표했습니다", "삼성전자가 인수를 발표했습니다"
   Return a Korean news search query.

=== RULES ===
- Default to "ai_video" when uncertain — it's the safest choice
- "stock_photo" only when a CONCRETE PHYSICAL THING is the main subject
- "news_article" only when a SPECIFIC EVENT or PERSON'S STATEMENT is the focus
- Output ONLY valid JSON array, no explanation

=== OUTPUT FORMAT ===
[
  {"index": 1, "type": "ai_video", "query": null},
  {"index": 2, "type": "stock_photo", "query": "구리 원자재 광산"},
  {"index": 3, "type": "news_article", "query": "트럼프 관세 발표 2026"}
]"""

    def classify_segments(self, segments: List[str]) -> List[Dict]:
        """
        분절 리스트를 받아 각각의 미디어 타입 분류.
        Returns: [{"index": 1, "text": "...", "media_type": "ai_video", "query": None}, ...]
        """
        if not segments:
            return []

        # LLM 사용 가능하면 배치 분류
        if self.use_llm:
            try:
                return self._classify_with_llm(segments)
            except Exception as e:
                print(f"⚠️ LLM 분류 실패, 규칙 기반 폴백: {e}")

        # 폴백: 규칙 기반 분류
        return self._classify_rule_based(segments)

    def _classify_with_llm(self, segments: List[str]) -> List[Dict]:
        """LLM 기반 분류"""
        user_prompt = "Classify each segment:\n\n"
        for i, seg in enumerate(segments, 1):
            user_prompt += f"{i}. {seg}\n"

        response = self.call_llm(
            user_prompt=user_prompt,
            system=self.CLASSIFIER_SYSTEM,
            model=self.llm_model
        )

        # JSON 파싱
        # 응답에서 JSON 배열 추출
        json_match = re.search(r'\[.*\]', response, re.DOTALL)
        if not json_match:
            raise ValueError(f"LLM 응답에서 JSON 추출 실패: {response[:200]}")

        classifications = json.loads(json_match.group())

        results = []
        for i, seg in enumerate(segments):
            if i < len(classifications):
                cls = classifications[i]
                media_type = cls.get("type", "ai_video")
                query = cls.get("query")
            else:
                media_type = "ai_video"
                query = None

            # 유효한 타입인지 검증
            if media_type not in ("ai_video", "stock_photo", "news_article"):
                media_type = "ai_video"
                query = None

            results.append({
                "index": i + 1,
                "text": seg,
                "media_type": media_type,
                "query": query,
            })

        return results

    def _classify_rule_based(self, segments: List[str]) -> List[Dict]:
        """규칙 기반 분류 (LLM 폴백)"""
        results = []
        for i, seg in enumerate(segments):
            media_type, query = self._classify_single_rule(seg)
            results.append({
                "index": i + 1,
                "text": seg,
                "media_type": media_type,
                "query": query,
            })
        return results

    def _classify_single_rule(self, text: str) -> tuple:
        """단일 분절 규칙 기반 분류"""
        # 뉴스 키워드 체크
        news_score = sum(1 for kw in self.NEWS_KEYWORDS if kw in text)
        # 사진 키워드 체크 — "은", "금" 같은 짧은 단어 오탐 방지
        # "금값", "금 가격" 등 복합어로 이미 대체했으므로 남은 키워드는 3글자 이상
        photo_score = sum(1 for kw in self.PHOTO_KEYWORDS if kw in text and len(kw) >= 2)

        if news_score >= 2:
            # 핵심 명사 추출하여 검색어 생성
            query = self._extract_news_query(text)
            return "news_article", query
        elif photo_score >= 1 and news_score == 0:
            query = self._extract_photo_query(text)
            return "stock_photo", query
        else:
            return "ai_video", None

    # 사진 검색 시 맥락 보강 (한글 키워드 → 검색 쿼리)
    # en_query는 Wikimedia Commons 검색용 (영어가 결과 풍부)
    PHOTO_QUERY_ENHANCE = {
        "구리": {"query": "구리 원자재", "en_query": "copper ore mineral"},
        "금값": {"query": "금 골드바", "en_query": "gold bars vault"},
        "금 가격": {"query": "금 골드바", "en_query": "gold bars vault"},
        "은 가격": {"query": "은 실버바", "en_query": "silver bars bullion"},
        "원유": {"query": "원유 유전", "en_query": "crude oil drilling"},
        "반도체": {"query": "반도체 칩 웨이퍼", "en_query": "semiconductor wafer"},
        "칩": {"query": "반도체 칩", "en_query": "semiconductor chip"},
        "웨이퍼": {"query": "반도체 웨이퍼", "en_query": "silicon wafer"},
        "배터리": {"query": "리튬이온 배터리", "en_query": "lithium battery"},
        "전기차": {"query": "전기차", "en_query": "electric car charging"},
        "자동차": {"query": "자동차", "en_query": "automobile factory"},
        "GPU": {"query": "GPU 그래픽카드", "en_query": "GPU graphics card"},
        "공장": {"query": "공장", "en_query": "factory manufacturing"},
        "광산": {"query": "광산", "en_query": "mining ore"},
        "발전소": {"query": "발전소", "en_query": "power plant"},
        "데이터센터": {"query": "데이터센터", "en_query": "data center server"},
        "서버": {"query": "서버 데이터센터", "en_query": "server rack data center"},
        "태양광 패널": {"query": "태양광 패널", "en_query": "solar panel farm"},
        "풍력 터빈": {"query": "풍력 터빈", "en_query": "wind turbine farm"},
        "리튬": {"query": "리튬 광산", "en_query": "lithium mine"},
        "니켈": {"query": "니켈", "en_query": "nickel ore"},
        "알루미늄": {"query": "알루미늄", "en_query": "aluminum smelter"},
        "천연가스": {"query": "천연가스", "en_query": "natural gas pipeline"},
        "우라늄": {"query": "우라늄", "en_query": "uranium fuel rod"},
        "스마트폰": {"query": "스마트폰", "en_query": "smartphone"},
    }

    def _extract_photo_query(self, text: str) -> str:
        """사진 검색 쿼리 추출 (맥락 보강, 영어 쿼리 포함)"""
        for kw in self.PHOTO_KEYWORDS:
            if kw in text:
                enhanced = self.PHOTO_QUERY_ENHANCE.get(kw)
                if enhanced:
                    # 영어 쿼리를 우선 반환 (Wikimedia 검색에 유리)
                    return enhanced.get("en_query", enhanced.get("query", kw))
                return kw
        return text[:20]

    def _extract_news_query(self, text: str) -> str:
        """뉴스 검색 쿼리 추출 (핵심 키워드)"""
        # 간단히 텍스트 앞부분 사용
        clean = re.sub(r'[.!?]', '', text).strip()
        return clean[:30] if len(clean) > 30 else clean

    def classify_script(self, script: str) -> List[Dict]:
        """
        전체 대본 → 분절 + 분류.
        문장 단위로 분절한 뒤 각각 분류.
        """
        # 분절 분리 (빈 줄 → 문장 단위)
        paragraphs = re.split(r'\n\s*\n', script.strip())
        segments = []
        for para in paragraphs:
            sentences = re.split(r'(?<=[.!?])\s+', para.strip())
            for s in sentences:
                s = s.strip()
                if s:
                    segments.append(s)

        return self.classify_segments(segments)

    def format_results(self, results: List[Dict]) -> str:
        """분류 결과를 보기 좋게 포맷"""
        type_icons = {
            "ai_video": "🎬",
            "stock_photo": "📷",
            "news_article": "📰",
        }
        type_labels = {
            "ai_video": "AI 영상",
            "stock_photo": "사진 검색",
            "news_article": "기사 검색",
        }

        lines = ["**[미디어 소스 분류 결과]**\n"]
        counts = {"ai_video": 0, "stock_photo": 0, "news_article": 0}

        for r in results:
            mt = r["media_type"]
            counts[mt] = counts.get(mt, 0) + 1
            icon = type_icons.get(mt, "❓")
            label = type_labels.get(mt, mt)
            query_info = f' → 검색어: "{r["query"]}"' if r.get("query") else ""

            lines.append(f"[분절 {r['index']}] {icon} {label}{query_info}")
            lines.append(f"  원문: {r['text']}")
            lines.append("")

        # 요약
        summary_parts = []
        for mt, label in type_labels.items():
            if counts.get(mt, 0) > 0:
                icon = type_icons[mt]
                summary_parts.append(f"{icon} {label}: {counts[mt]}개")

        lines.insert(1, " | ".join(summary_parts) + "\n")
        return "\n".join(lines)


if __name__ == "__main__":
    classifier = MediaSourceClassifier()

    test_script = """구리 가격이 톤당 1만 달러를 돌파했습니다.

이는 전기차와 재생에너지 수요 폭발로 인한 것입니다.

트럼프 대통령이 중국산 구리에 25% 관세를 부과한다고 발표했습니다.

시장은 공포에 빠졌고, 원자재 관련주가 일제히 급락했습니다.

반도체 공장 증설 계획이 발표되면서 구리 수요는 더욱 늘어날 전망입니다."""

    print("=== 미디어 소스 분류 테스트 ===\n")
    results = classifier.classify_script(test_script)
    print(classifier.format_results(results))
