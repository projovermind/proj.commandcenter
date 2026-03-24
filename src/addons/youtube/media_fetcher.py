#!/usr/bin/env python3
"""
미디어 소스 검색/다운로드기
stock_photo -> 이미지 검색 및 다운로드
news_article -> 한글 뉴스 기사 검색

사용:
    fetcher = MediaFetcher()
    # 이미지 검색
    result = fetcher.fetch_image("구리 원자재", save_dir="/tmp/media")
    # 뉴스 검색
    result = fetcher.fetch_news("트럼프 관세 발표")
"""

import os
import sys
import time
from typing import Dict, List
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401

from addons.youtube._image_search import ImageSearchMixin
from addons.youtube._news_search import NewsSearchMixin


class MediaFetcher(ImageSearchMixin, NewsSearchMixin):
    """이미지/뉴스 검색 및 다운로드"""

    def __init__(self, save_dir: str = None):
        self.save_dir = save_dir or os.path.join(os.path.dirname(__file__), "output", "media")
        os.makedirs(self.save_dir, exist_ok=True)

        # API 키 로드
        try:
            from utils.config import load_secrets
            secrets = load_secrets()
        except Exception:
            secrets = {}

        self.serpapi_key = secrets.get("serpapi_key", "")
        self.pexels_key = secrets.get("pexels_api_key", "")

    # ================================================================
    # 통합: 분류 결과 기반 일괄 처리
    # ================================================================

    def fetch_all(self, classified_segments: List[Dict]) -> List[Dict]:
        """
        MediaSourceClassifier 결과를 받아서 일괄 미디어 검색.
        ai_video 타입은 그대로 통과, stock_photo/news_article은 검색 수행.

        Input: classify_segments() 결과
        Output: 각 항목에 media_result 추가
        """
        results = []
        fetch_count = 0
        for seg in classified_segments:
            entry = dict(seg)  # 원본 복사

            # 필드명 호환: query/search_query, index/segment
            query = seg.get("query") or seg.get("search_query")
            idx = seg.get("index") or seg.get("segment", 0)

            if seg["media_type"] == "stock_photo" and query:
                if fetch_count > 0:
                    time.sleep(2)  # 이미지 검색 간 딜레이 (rate limit 방지)
                media_result = self.fetch_image(query, idx)
                entry["media_result"] = media_result
                fetch_count += 1

            elif seg["media_type"] == "news_article" and query:
                media_result = self.fetch_news(query)
                entry["media_result"] = media_result

            else:
                entry["media_result"] = None

            results.append(entry)

        return results

    def format_fetch_results(self, results: List[Dict]) -> str:
        """검색 결과를 보기 좋게 포맷"""
        lines = ["**[미디어 소스 검색 결과]**\n"]

        for r in results:
            mt = r["media_type"]
            mr = r.get("media_result")

            if mt == "ai_video":
                lines.append(f"[분절 {r['index']}] AI 영상 생성 예정")
                lines.append(f"  원문: {r['text']}")

            elif mt == "stock_photo":
                if mr and mr.get("success"):
                    lines.append(f"[분절 {r['index']}] 사진 다운로드 완료")
                    lines.append(f"  원문: {r['text']}")
                    lines.append(f"  파일: {mr['file_path']}")
                    lines.append(f"  출처: {mr['source']}")
                else:
                    lines.append(f"[분절 {r['index']}] 사진 검색 실패")
                    lines.append(f"  원문: {r['text']}")
                    lines.append(f"  검색어: {r.get('query', 'N/A')}")
                    if mr:
                        lines.append(f"  사유: {mr.get('message', '결과 없음')}")

            elif mt == "news_article":
                if mr and mr.get("success") and mr.get("articles"):
                    art = mr["articles"][0]
                    lines.append(f"[분절 {r['index']}] 기사 검색 완료")
                    lines.append(f"  원문: {r['text']}")
                    lines.append(f"  기사: {art['title']}")
                    lines.append(f"  링크: {art['link']}")
                    lines.append(f"  출처: {art.get('source', 'N/A')}")
                else:
                    lines.append(f"[분절 {r['index']}] 기사 검색 실패")
                    lines.append(f"  원문: {r['text']}")
                    lines.append(f"  검색어: {r.get('query', 'N/A')}")

            lines.append("")

        return "\n".join(lines)


if __name__ == "__main__":
    fetcher = MediaFetcher(save_dir="/tmp/commandcenter_media")

    # 뉴스 검색 테스트
    print("=== 뉴스 검색 테스트 ===")
    news = fetcher.fetch_news("구리 가격 상승")
    if news["success"]:
        for art in news["articles"]:
            print(f"  {art['title']}")
            print(f"     {art['link']}")
            print(f"     출처: {art['source']}")
            print()
    else:
        print("  뉴스 검색 실패")

    print("\n=== 이미지 검색 테스트 ===")
    img = fetcher.fetch_image("구리 원자재", index=1)
    print(f"  성공: {img['success']}")
    print(f"  소스: {img['source']}")
    if img.get("file_path"):
        print(f"  파일: {img['file_path']}")
