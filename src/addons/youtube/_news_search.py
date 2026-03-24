#!/usr/bin/env python3
"""
뉴스 검색 Mixin (MediaFetcher용)
Naver RSS, SerpAPI Google News, Google News RSS 순서로 검색
"""

import urllib.parse
from typing import Dict, List


class NewsSearchMixin:
    """뉴스 검색 전략 (우선순위: Naver RSS > SerpAPI > Google News RSS)"""

    def fetch_news(self, query: str, max_results: int = 3) -> Dict:
        """
        한글 뉴스 검색 (Naver RSS -> SerpAPI 폴백).
        Returns: {
            "success": bool,
            "articles": [{"title": str, "link": str, "description": str, "source": str}],
            "query": str
        }
        """
        # 1차: Naver 뉴스 RSS (무료)
        articles = self._search_naver_news_rss(query, max_results)
        if articles:
            return {"success": True, "articles": articles, "query": query, "source": "naver_rss"}

        # 2차: SerpAPI Google News
        if self.serpapi_key:
            articles = self._search_serpapi_news(query, max_results)
            if articles:
                return {"success": True, "articles": articles, "query": query, "source": "google_news"}

        # 3차: Google News RSS (무료)
        articles = self._search_google_news_rss(query, max_results)
        if articles:
            return {"success": True, "articles": articles, "query": query, "source": "google_news_rss"}

        return {"success": False, "articles": [], "query": query, "source": "none"}

    def _search_naver_news_rss(self, query: str, max_results: int) -> List[Dict]:
        """Naver 뉴스 RSS 검색 (무료, 키 불필요)"""
        import feedparser
        from bs4 import BeautifulSoup

        encoded_query = urllib.parse.quote(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded_query}+site:naver.com&hl=ko&gl=KR&ceid=KR:ko"

        try:
            feed = feedparser.parse(rss_url)
        except Exception as e:
            print(f"Naver RSS 검색 실패: {e}")
            return []

        articles = []
        for entry in feed.entries[:max_results]:
            title = entry.get("title", "")
            link = entry.get("link", "")
            # HTML 태그 제거
            desc = entry.get("summary", entry.get("description", ""))
            if desc:
                desc = BeautifulSoup(desc, "html.parser").get_text()

            articles.append({
                "title": title,
                "link": link,
                "description": desc[:200] if desc else "",
                "source": entry.get("source", {}).get("title", "Naver"),
                "published": entry.get("published", ""),
            })

        return articles

    def _search_serpapi_news(self, query: str, max_results: int) -> List[Dict]:
        """SerpAPI Google News 검색"""
        import requests

        params = {
            "engine": "google_news",
            "q": query,
            "api_key": self.serpapi_key,
            "gl": "kr",
            "hl": "ko",
        }

        try:
            resp = requests.get("https://serpapi.com/search", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"SerpAPI 뉴스 검색 실패: {e}")
            return []

        news_results = data.get("news_results", [])
        articles = []
        for item in news_results[:max_results]:
            articles.append({
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "description": item.get("snippet", ""),
                "source": item.get("source", {}).get("name", ""),
                "published": item.get("date", ""),
                "thumbnail": item.get("thumbnail", ""),
            })

        return articles

    def _search_google_news_rss(self, query: str, max_results: int) -> List[Dict]:
        """Google News RSS (무료 폴백)"""
        import feedparser
        from bs4 import BeautifulSoup

        encoded_query = urllib.parse.quote(query)
        rss_url = f"https://news.google.com/rss/search?q={encoded_query}&hl=ko&gl=KR&ceid=KR:ko"

        try:
            feed = feedparser.parse(rss_url)
        except Exception as e:
            print(f"Google News RSS 검색 실패: {e}")
            return []

        articles = []
        for entry in feed.entries[:max_results]:
            title = entry.get("title", "")
            link = entry.get("link", "")
            desc = entry.get("summary", entry.get("description", ""))
            if desc:
                desc = BeautifulSoup(desc, "html.parser").get_text()

            articles.append({
                "title": title,
                "link": link,
                "description": desc[:200] if desc else "",
                "source": entry.get("source", {}).get("title", "Google News"),
                "published": entry.get("published", ""),
            })

        return articles
