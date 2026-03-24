"""검색 트렌드 분석 — YouTube + Google Trends + Naver 복합 스코어링.

3개 소스에서 검색량/경쟁률 데이터를 수집하여 복합 스코어를 산출합니다.
"""

from __future__ import annotations

import logging
import re
import time
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Optional

log = logging.getLogger(__name__)

_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ko-KR,ko;q=0.9,en;q=0.8",
}


@dataclass
class YouTubeSearchResult:
    """검색 분석 결과 (하위 호환용 이름 유지)."""
    query: str
    estimated_results: int = 0
    video_count_estimate: int = 0
    competition_score: int = 3      # 1~5, 높을수록 블루오션
    search_volume_score: int = 3    # 1~5, 높을수록 관심 높음
    # 개별 소스 원시값
    yt_estimated: int = 0
    google_trend: int = 0           # 0~100
    naver_suggest_count: int = 0    # 자동완성 수
    error: Optional[str] = None


# ── YouTube ──────────────────────────────────────────────

def _fetch_youtube_search(query: str) -> tuple[int, int]:
    encoded_q = urllib.parse.quote(query)
    url = f"https://www.youtube.com/results?search_query={encoded_q}"
    req = urllib.request.Request(url, headers=_HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            html = resp.read().decode("utf-8", errors="ignore")
        estimated = 0
        match = re.search(r'"estimatedResults"\s*:\s*"(\d+)"', html)
        if match:
            estimated = int(match.group(1))
        video_count = len(re.findall(r'"videoRenderer"', html))
        return estimated, video_count
    except Exception as e:
        log.debug("YouTube 검색 실패 (%s): %s", query, e)
        return 0, 0


# ── Google Trends ────────────────────────────────────────

def _simplify_for_trends(query: str) -> str:
    """Google Trends용 핵심 키워드 추출 (1~2단어).

    "삼성전자 반도체 주가 전망" → "삼성전자"
    "LMT 방산주 배당" → "LMT 방산"
    """
    words = query.split()
    if not words:
        return query
    # 불필요한 일반 단어 제거
    stopwords = {"주가", "전망", "투자", "분석", "영향", "기회", "전략", "시장", "수익",
                 "변동", "변동성", "관련", "관련주", "어떻게", "주식", "종목"}
    filtered = [w for w in words if w not in stopwords]
    if not filtered:
        filtered = words
    return " ".join(filtered[:2])


def _fetch_google_trends(queries: list[str]) -> dict[str, int]:
    """Google Trends에서 7일간 상대 관심도 조회 (0~100).

    검색어를 핵심 1~2단어로 단순화 후 조회.
    pytrends는 5개까지 비교 가능 → 5개씩 배치 처리.
    """
    results = {q: 0 for q in queries}
    try:
        from pytrends.request import TrendReq
    except ImportError:
        log.warning("pytrends 미설치 — Google Trends 스킵")
        return results

    # 원본 → 단순화 매핑 (중복 제거)
    simplified = {}
    for q in queries:
        simplified[q] = _simplify_for_trends(q)

    # 유니크 키워드만 조회
    unique_kws = list(dict.fromkeys(simplified.values()))

    try:
        pytrends = TrendReq(hl="ko", tz=540, timeout=(10, 25))
        kw_scores: dict[str, int] = {}

        for i in range(0, len(unique_kws), 5):
            batch = unique_kws[i:i + 5]
            try:
                pytrends.build_payload(batch, timeframe="now 7-d", geo="KR")
                df = pytrends.interest_over_time()
                if not df.empty:
                    for kw in batch:
                        if kw in df.columns:
                            kw_scores[kw] = int(df[kw].mean())
                if i + 5 < len(unique_kws):
                    time.sleep(1)
            except Exception as e:
                log.debug("Google Trends 배치 실패: %s", e)

        # 원본 쿼리에 매핑
        for q in queries:
            results[q] = kw_scores.get(simplified[q], 0)

    except Exception as e:
        log.warning("Google Trends 초기화 실패: %s", e)

    success = sum(1 for v in results.values() if v > 0)
    log.info("Google Trends: %d/%d 성공 (유니크 키워드 %d개)", success, len(queries), len(unique_kws))
    return results


# ── Naver 자동완성 ───────────────────────────────────────

def _fetch_naver_suggest(query: str) -> int:
    """네이버 자동완성 결과 수 반환 (검색 관심도 프록시)."""
    try:
        encoded = urllib.parse.quote(query)
        url = (
            f"https://ac.search.naver.com/nx/ac?q={encoded}"
            "&con=1&frm=nv&ans=2&r_format=json&r_enc=UTF-8"
            "&r_unicode=0&t_koreng=1&run=2&rev=4&q_enc=UTF-8&st=100"
        )
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        import json
        with urllib.request.urlopen(req, timeout=8) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return sum(len(group) for group in data.get("items", []))
    except Exception as e:
        log.debug("Naver 자동완성 실패 (%s): %s", query, e)
        return 0


# ── 복합 스코어링 ────────────────────────────────────────

def _score_competition(yt_estimated: int) -> int:
    """YouTube 결과 수 기반 경쟁률 (1~5). 적을수록 좋음."""
    if yt_estimated == 0:
        return 3
    if yt_estimated < 10_000:
        return 5
    if yt_estimated < 50_000:
        return 4
    if yt_estimated < 200_000:
        return 3
    if yt_estimated < 1_000_000:
        return 2
    return 1


def _score_volume(yt_estimated: int, google_trend: int, naver_count: int) -> int:
    """3개 소스 복합 검색량 스코어 (1~5).

    가중치: Google Trends 50% + YouTube 30% + Naver 20%
    """
    # 각 소스를 0~5로 정규화
    # YouTube
    if yt_estimated >= 1_000_000:
        yt_score = 5.0
    elif yt_estimated >= 200_000:
        yt_score = 4.0
    elif yt_estimated >= 50_000:
        yt_score = 3.0
    elif yt_estimated >= 10_000:
        yt_score = 2.0
    elif yt_estimated > 0:
        yt_score = 1.0
    else:
        yt_score = 0.0

    # Google Trends (0~100 → 0~5)
    gt_score = min(google_trend / 20.0, 5.0)

    # Naver 자동완성 (0~20개 → 0~5)
    nv_score = min(naver_count / 4.0, 5.0)

    # 가중 합산
    composite = gt_score * 0.5 + yt_score * 0.3 + nv_score * 0.2

    # 1~5 스케일로 반올림 (최소 1)
    return max(1, min(5, round(composite)))


# ── 공개 API ─────────────────────────────────────────────

def evaluate_topic(query: str, google_trend: int = 0, naver_count: int = 0) -> YouTubeSearchResult:
    """단일 주제 평가."""
    try:
        yt_est, video_count = _fetch_youtube_search(query)
        return YouTubeSearchResult(
            query=query,
            estimated_results=yt_est,
            video_count_estimate=video_count,
            competition_score=_score_competition(yt_est),
            search_volume_score=_score_volume(yt_est, google_trend, naver_count),
            yt_estimated=yt_est,
            google_trend=google_trend,
            naver_suggest_count=naver_count,
        )
    except Exception as e:
        return YouTubeSearchResult(query=query, error=str(e))


def batch_evaluate(queries: list[str], delay: float = 1.0) -> dict[str, YouTubeSearchResult]:
    """3개 소스 복합 분석.

    1) Google Trends 일괄 조회 (배치)
    2) Naver 자동완성 일괄 조회
    3) YouTube 개별 조회 + 복합 스코어 산출
    """
    # 1. Google Trends (배치로 한번에)
    log.info("Google Trends 조회 (%d개)...", len(queries))
    gt_scores = _fetch_google_trends(queries)

    # 2. Naver 자동완성
    log.info("Naver 자동완성 조회 (%d개)...", len(queries))
    naver_counts = {}
    for q in queries:
        naver_counts[q] = _fetch_naver_suggest(q)
        time.sleep(0.3)
    nv_success = sum(1 for v in naver_counts.values() if v > 0)
    log.info("Naver 자동완성: %d/%d 성공", nv_success, len(queries))

    # 3. YouTube + 복합 스코어
    log.info("YouTube 검색 조회 (%d개)...", len(queries))
    results = {}
    for i, q in enumerate(queries):
        results[q] = evaluate_topic(
            q,
            google_trend=gt_scores.get(q, 0),
            naver_count=naver_counts.get(q, 0),
        )
        if i < len(queries) - 1:
            time.sleep(delay)

    success = sum(1 for r in results.values() if not r.error)
    log.info("복합 검색 분석 완료: %d/%d 성공", success, len(queries))
    return results
