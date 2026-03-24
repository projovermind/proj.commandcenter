#!/usr/bin/env python3
"""
이미지 검색 Mixin (MediaFetcher용)
SerpAPI, Pexels, Wikimedia Commons, DuckDuckGo 순서로 검색 + 다운로드
"""

import os
import re
import time
import urllib.parse
from typing import Dict, Optional


class ImageSearchMixin:
    """이미지 검색 전략 (우선순위: SerpAPI > Pexels > Wikimedia > DuckDuckGo)"""

    def fetch_image(self, query: str, index: int = 0) -> Dict:
        """
        이미지 검색 + 다운로드.
        Returns: {"success": bool, "file_path": str, "source": str, "url": str, "query": str}
        """
        # SerpAPI 시도
        if self.serpapi_key:
            result = self._search_serpapi_images(query, index)
            if result and result.get("success"):
                return result

        # Pexels 시도
        if self.pexels_key:
            result = self._search_pexels(query, index)
            if result and result.get("success"):
                return result

        # 무료 폴백 1: Wikimedia Commons (안정적, 키 불필요)
        result = self._search_wikimedia(query, index)
        if result and result.get("success"):
            return result

        # 무료 폴백 2: DuckDuckGo 이미지 검색 (키 불필요, rate limit 있음)
        result = self._search_duckduckgo_images(query, index)
        if result and result.get("success"):
            return result

        return {
            "success": False,
            "file_path": None,
            "source": "none",
            "url": None,
            "query": query,
            "message": "이미지 검색 실패. 모든 소스에서 결과를 찾지 못했습니다.",
        }

    def _search_serpapi_images(self, query: str, index: int) -> Optional[Dict]:
        """SerpAPI Google Images 검색"""
        import requests

        params = {
            "engine": "google_images",
            "q": query,
            "api_key": self.serpapi_key,
            "num": 5,
            "safe": "active",
            # 상업적 사용 가능한 이미지 우선
            "tbs": "il:cl",
        }

        try:
            resp = requests.get("https://serpapi.com/search", params=params, timeout=15)
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"SerpAPI 이미지 검색 실패: {e}")
            return None

        images = data.get("images_results", [])
        if not images:
            return None

        # 첫 번째 결과 다운로드
        img_info = images[0]
        img_url = img_info.get("original", img_info.get("thumbnail"))

        if not img_url:
            return None

        file_path = self._download_image(img_url, query, index)
        return {
            "success": bool(file_path),
            "file_path": file_path,
            "source": "google_images",
            "url": img_url,
            "query": query,
            "title": img_info.get("title", ""),
        }

    def _search_pexels(self, query: str, index: int) -> Optional[Dict]:
        """Pexels API 이미지 검색"""
        import requests

        headers = {"Authorization": self.pexels_key}
        params = {"query": query, "per_page": 5, "locale": "ko-KR"}

        try:
            resp = requests.get(
                "https://api.pexels.com/v1/search",
                headers=headers, params=params, timeout=15
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"Pexels 검색 실패: {e}")
            return None

        photos = data.get("photos", [])
        if not photos:
            return None

        photo = photos[0]
        img_url = photo.get("src", {}).get("large2x") or photo.get("src", {}).get("original")
        if not img_url:
            return None

        file_path = self._download_image(img_url, query, index)
        return {
            "success": bool(file_path),
            "file_path": file_path,
            "source": "pexels",
            "url": img_url,
            "query": query,
            "photographer": photo.get("photographer", ""),
        }

    def _search_wikimedia(self, query: str, index: int) -> Optional[Dict]:
        """Wikimedia Commons 이미지 검색 (무료, 안정적, 키 불필요)"""
        import requests

        params = {
            "action": "query",
            "format": "json",
            "generator": "search",
            "gsrnamespace": "6",  # File namespace
            "gsrsearch": query,
            "gsrlimit": "5",
            "prop": "imageinfo",
            "iiprop": "url|size|mime",
            "iiurlwidth": "1280",
        }

        try:
            resp = requests.get(
                "https://commons.wikimedia.org/w/api.php",
                params=params,
                timeout=15,
                headers={"User-Agent": "CommandCenter/1.0 (video production tool)"},
            )
            resp.raise_for_status()
            data = resp.json()
        except Exception as e:
            print(f"Wikimedia 검색 실패: {e}")
            return None

        pages = data.get("query", {}).get("pages", {})
        if not pages:
            return None

        # 이미지 파일만 필터 (svg, audio 제외)
        tried = 0
        for page_id, page in sorted(pages.items(), key=lambda x: x[1].get("index", 999)):
            imageinfo = page.get("imageinfo", [{}])[0]
            mime = imageinfo.get("mime", "")
            if not mime.startswith("image/") or "svg" in mime:
                continue

            # 충분한 크기인지 확인
            width = imageinfo.get("width", 0)
            if width < 400:
                continue

            # 썸네일 URL 사용 (적절한 크기)
            img_url = imageinfo.get("thumburl") or imageinfo.get("url")
            if not img_url:
                continue

            if tried > 0:
                time.sleep(1)  # Wikimedia rate limit 방지
            tried += 1

            file_path = self._download_image(img_url, query, index)
            if file_path:
                return {
                    "success": True,
                    "file_path": file_path,
                    "source": "wikimedia",
                    "url": img_url,
                    "query": query,
                    "title": page.get("title", ""),
                    "license": "Wikimedia Commons (CC)",
                }

        return None

    def _search_duckduckgo_images(self, query: str, index: int) -> Optional[Dict]:
        """DuckDuckGo 이미지 검색 (무료, 키 불필요)"""
        import requests

        headers = {
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
        }

        for attempt in range(3):
            try:
                if attempt > 0:
                    time.sleep(2 * attempt)  # 재시도 시 점진적 대기

                # 1단계: vqd 토큰 획득
                token_resp = requests.get(
                    "https://duckduckgo.com/",
                    params={"q": query},
                    headers=headers,
                    timeout=10,
                )
                vqd_match = re.search(r'vqd="([^"]+)"', token_resp.text)
                if not vqd_match:
                    vqd_match = re.search(r'vqd=([^&"\']+)', token_resp.text)
                if not vqd_match:
                    continue

                vqd = vqd_match.group(1)
                time.sleep(1)  # 토큰 획득 후 잠시 대기

                # 2단계: 이미지 검색 API
                img_resp = requests.get(
                    "https://duckduckgo.com/i.js",
                    params={
                        "l": "kr-kr",
                        "o": "json",
                        "q": query,
                        "vqd": vqd,
                        "f": ",,,,,",
                        "p": "1",
                    },
                    headers=headers,
                    timeout=10,
                )
                if img_resp.status_code == 403:
                    continue  # 재시도
                img_resp.raise_for_status()
                data = img_resp.json()
                break
            except Exception as e:
                if attempt == 2:
                    print(f"DuckDuckGo 이미지 검색 실패 (3회 시도): {e}")
                    return None
                continue
        else:
            return None

        results = data.get("results", [])
        if not results:
            return None

        # 적절한 크기의 이미지 선택 (너무 작은 것 제외)
        img_url = None
        for r in results[:5]:
            url_candidate = r.get("image", "")
            width = r.get("width", 0)
            height = r.get("height", 0)
            if url_candidate and width >= 400 and height >= 300:
                img_url = url_candidate
                break

        if not img_url and results:
            img_url = results[0].get("image")

        if not img_url:
            return None

        file_path = self._download_image(img_url, query, index)
        return {
            "success": bool(file_path),
            "file_path": file_path,
            "source": "duckduckgo",
            "url": img_url,
            "query": query,
        }

    def _download_image(self, url: str, query: str, index: int) -> Optional[str]:
        """이미지 URL -> 로컬 파일 다운로드"""
        import requests

        # 파일명 생성 (안전한 문자만)
        safe_query = re.sub(r'[^\w가-힣]', '_', query)[:20]
        ext = ".jpg"
        # URL에서 확장자 추출 시도
        url_path = urllib.parse.urlparse(url).path
        if "." in url_path.split("/")[-1]:
            detected_ext = "." + url_path.split(".")[-1].lower()
            if detected_ext in (".jpg", ".jpeg", ".png", ".webp", ".gif"):
                ext = detected_ext

        filename = f"photo_{index:02d}_{safe_query}{ext}"
        file_path = os.path.join(self.save_dir, filename)

        for attempt in range(3):
            try:
                if attempt > 0:
                    time.sleep(2 * attempt)
                resp = requests.get(url, timeout=30, stream=True, headers={
                    "User-Agent": "CommandCenter/1.0 (video production tool)"
                })
                if resp.status_code == 429:
                    continue  # rate limit -> 재시도
                resp.raise_for_status()

                with open(file_path, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)

                file_size = os.path.getsize(file_path)
                if file_size < 1000:  # 1KB 미만이면 실패
                    os.remove(file_path)
                    return None

                return file_path

            except Exception as e:
                if attempt == 2:
                    print(f"이미지 다운로드 실패: {e}")
                    if os.path.exists(file_path):
                        os.remove(file_path)
                    return None
                continue
        return None
