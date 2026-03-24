"""주제 추천도 계산 — LLM 기반 주제 생성 + YouTube 스코어링."""

from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any

from utils.llm_client import call_llm, LLMModel

from .youtube_trends import batch_evaluate, YouTubeSearchResult

log = logging.getLogger(__name__)


@dataclass
class TopicRecommendation:
    """주제 추천 결과."""
    category: str           # kr_stocks, us_stocks, market, insight, valuechain, thesis
    title: str              # 주제 제목
    search_query: str       # YouTube 검색어
    competition_score: int = 3  # ⚔️ 경쟁률 (1~5)
    search_volume_score: int = 3  # 🔍 검색량 (1~5, 복합)
    # 개별 소스 원시값
    yt_estimated: int = 0
    google_trend: int = 0
    naver_suggest: int = 0
    beneficiaries: list = field(default_factory=list)  # 수혜종목 리스트 (hot_theme용)


def generate_topics(context_summary: str, model: str = LLMModel.FAST) -> dict[str, list[dict]]:
    """LLM으로 주제 생성.

    Args:
        context_summary: Overmind 데이터 요약
        model: LLM 모델명

    Returns:
        카테고리별 주제 리스트
    """
    prompt = f"""당신은 한국 투자 유튜브 채널의 콘텐츠 기획자입니다.
타겟: 40~60대 한국인 개인투자자

[오늘의 투자 데이터]
{context_summary}

[핵심 원칙]
- 핵심 구조: "뜨거운 시황 이슈 → 그래서 어떤 종목이 수혜?" 흐름
- 오늘 데이터에서 실제로 움직이고 있는 시황/테마를 먼저 잡고, 거기서 수혜 종목을 연결
- 제목은 짧게. 시황 키워드 + 수혜 종목명 조합
- search_query는 사람들이 실제로 검색할 법한 키워드 (한국어, 2~4단어)

[카테고리]
1. hot_theme: 오늘 가장 뜨거운 시황/테마 5개
   - 데이터에서 실제 뉴스 강도, 섹터 변화, 매크로 시그널이 감지된 이슈
   - 각 주제에 title + search_query + beneficiaries(수혜종목 2~3개, 종목명+이유)
2. kr_pick: 국내 수혜종목 TOP 3
   - hot_theme에서 파생된 국내 구체적 종목 (수급/실적/테마 근거)
3. us_pick: 미국 수혜종목 TOP 4
   - hot_theme에서 파생된 미국 구체적 종목 (STRONG_BUY, SELL, 옵션 이상 등 데이터 근거)
4. contrarian: 역발상 주제 2개
   - 모두가 관심 없지만 데이터상 기회인 종목/섹터, 또는 과열 경고

⚠️ 예시의 종목/이슈를 그대로 복사하지 마세요. 반드시 오늘 데이터에서 도출하세요.

JSON 형식으로만 반환 (다른 텍스트 없이):
{{
  "hot_theme": [
    {{"title": "[시황 키워드] + [수혜 방향]", "search_query": "[검색어 2~4단어]", "beneficiaries": ["종목명 - 수혜 이유"]}},
    ...총 5개
  ],
  "kr_pick": [
    {{"title": "[종목명], [구체적 수혜 근거]", "search_query": "[종목명 주가 전망]"}},
    ...총 3개
  ],
  "us_pick": [
    {{"title": "[티커], [데이터 근거 시그널]", "search_query": "[종목명 주가]"}},
    ...총 4개
  ],
  "contrarian": [
    {{"title": "[역발상 포인트], [이유]", "search_query": "[관련 검색어]"}},
    ...총 2개
  ]
}}"""

    try:
        raw = call_llm(
            user_prompt=prompt,
            system="투자 유튜브 콘텐츠 기획 전문가. 데이터에 근거한 주제만 추천. JSON만 반환.",
            model=model,
            max_tokens=2000,
        ).strip()

        # JSON 추출
        json_str = _extract_json(raw)
        return json.loads(json_str)

    except Exception as e:
        log.error("LLM 주제 생성 실패: %s", e)
        return _fallback_topics()


def _extract_json(text: str) -> str:
    """응답에서 JSON 추출."""
    if "```" in text:
        parts = text.split("```")
        for part in parts:
            cleaned = part.strip()
            if cleaned.startswith("json"):
                cleaned = cleaned[4:].strip()
            if cleaned.startswith("{"):
                return cleaned

    start = text.find("{")
    end = text.rfind("}") + 1
    if start >= 0 and end > start:
        return text[start:end]
    return text


def _fallback_topics() -> dict[str, list[dict]]:
    """LLM 실패 시 기본 주제 — 빈 구조 반환 (하드코딩 주제 방지)."""
    log.warning("LLM 실패로 빈 주제 반환 — Discord에 실패 알림 전송 필요")
    return {
        "hot_theme": [],
        "kr_pick": [],
        "us_pick": [],
        "contrarian": [],
    }


def score_topics(
    topics: dict[str, list[dict]],
    youtube_delay: float = 1.0,
) -> dict[str, list[TopicRecommendation]]:
    """생성된 주제에 YouTube 스코어 부여.

    Args:
        topics: 카테고리별 주제 리스트
        youtube_delay: YouTube 검색 간 딜레이

    Returns:
        카테고리별 TopicRecommendation 리스트
    """
    # 모든 검색어 수집
    all_queries = []
    query_map: dict[str, tuple[str, dict]] = {}  # query → (category, topic_dict)

    for cat, topic_list in topics.items():
        if not isinstance(topic_list, list):
            continue
        for t in topic_list:
            q = t.get("search_query", t.get("title", ""))
            if q:
                all_queries.append(q)
                query_map[q] = (cat, t)

    # YouTube 일괄 평가
    log.info("YouTube 검색 평가 시작 (%d개 주제)...", len(all_queries))
    yt_results = batch_evaluate(all_queries, delay=youtube_delay)

    # 결과 매핑
    scored: dict[str, list[TopicRecommendation]] = {}
    for q, (cat, t) in query_map.items():
        yt = yt_results.get(q, YouTubeSearchResult(query=q))
        rec = TopicRecommendation(
            category=cat,
            title=t.get("title", q),
            search_query=q,
            competition_score=yt.competition_score,
            search_volume_score=yt.search_volume_score,
            yt_estimated=yt.yt_estimated,
            google_trend=yt.google_trend,
            naver_suggest=yt.naver_suggest_count,
            beneficiaries=t.get("beneficiaries", []),
        )
        scored.setdefault(cat, []).append(rec)

    return scored
