"""
Kling AI API Client
JWT 인증 및 영상 생성/상태확인/다운로드 API 호출 (동기 + 비동기)
"""

import time
import json
import os
import asyncio
import urllib.request
from typing import Dict, Optional

import jwt
import aiohttp

# Kling API 설정
KLING_ACCESS_KEY = "AD3RKHhkC4dFmGtatEnfLybe3J8tTH9L"
KLING_SECRET_KEY = "nKDd4bdndNpYJD3gHdPJ9QddTmaTHyEQ"
KLING_BASE_URL = "https://api-singapore.klingai.com"


class KlingAPIClient:
    def __init__(self):
        self.access_key = KLING_ACCESS_KEY
        self.secret_key = KLING_SECRET_KEY
        self.base_url = KLING_BASE_URL

    def encode_jwt_token(self) -> str:
        """JWT 토큰 생성"""
        headers = {"alg": "HS256", "typ": "JWT"}
        payload = {
            "iss": self.access_key,
            "exp": int(time.time()) + 1800,
            "nbf": int(time.time()) - 5
        }
        return jwt.encode(payload, self.secret_key, headers=headers)

    # ============================================
    # 동기 API
    # ============================================

    def create_video(self, prompt: str, duration: int = 5) -> Optional[str]:
        """영상 생성 요청"""
        authorization = self.encode_jwt_token()
        url = f"{self.base_url}/v1/videos/text2video"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {authorization}"
        }

        data = {
            "prompt": prompt,
            "duration": duration,
            "aspect_ratio": "16:9"
        }

        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode('utf-8'),
            headers=headers,
            method='POST'
        )

        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                if result.get('code') == 0:
                    return result['data']['task_id']
                else:
                    print(f"❌ 영상 생성 실패: {result}")
                    return None
        except Exception as e:
            print(f"❌ 요청 실패: {e}")
            return None

    def check_status(self, task_id: str) -> Optional[Dict]:
        """영상 상태 확인"""
        authorization = self.encode_jwt_token()
        url = f"{self.base_url}/v1/videos/text2video/{task_id}"

        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {authorization}"
        }

        req = urllib.request.Request(url, headers=headers, method='GET')

        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                result = json.loads(resp.read().decode('utf-8'))
                return result['data']
        except Exception as e:
            print(f"❌ 상태 확인 실패: {e}")
            return None

    def download_video(self, url: str, output_path: str) -> float:
        """영상 다운로드"""
        try:
            urllib.request.urlretrieve(url, output_path)
            return os.path.getsize(output_path) / (1024 * 1024)  # MB
        except Exception as e:
            print(f"❌ 다운로드 실패: {e}")
            return 0

    # ============================================
    # 비동기 API
    # ============================================

    async def create_video_async(self, prompt: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession) -> Optional[str]:
        """비동기 영상 생성 요청"""
        async with semaphore:
            authorization = self.encode_jwt_token()
            url = f"{self.base_url}/v1/videos/text2video"

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {authorization}"
            }

            data = {
                "prompt": prompt,
                "duration": 5,
                "aspect_ratio": "16:9"
            }

            try:
                async with session.post(url, json=data, headers=headers, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    result = await resp.json()
                    if result.get('code') == 0:
                        return result['data']['task_id']
                    else:
                        print(f"❌ 영상 생성 실패: {result}")
                        return None
            except asyncio.TimeoutError:
                print(f"❌ 요청 타임아웃")
                return None
            except Exception as e:
                print(f"❌ 요청 실패: {e}")
                return None

    async def check_status_async(self, task_id: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession) -> Optional[Dict]:
        """비동기 상태 확인"""
        async with semaphore:
            authorization = self.encode_jwt_token()
            url = f"{self.base_url}/v1/videos/text2video/{task_id}"

            headers = {
                "Content-Type": "application/json",
                "Authorization": f"Bearer {authorization}"
            }

            try:
                async with session.get(url, headers=headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    result = await resp.json()
                    return result['data']
            except Exception as e:
                print(f"❌ 상태 확인 실패: {e}")
                return None

    async def download_video_async(self, url: str, output_path: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession) -> float:
        """비동기 영상 다운로드"""
        async with semaphore:
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                    if resp.status == 200:
                        content = await resp.read()
                        with open(output_path, 'wb') as f:
                            f.write(content)
                        return len(content) / (1024 * 1024)  # MB
                    else:
                        print(f"❌ 다운로드 실패: HTTP {resp.status}")
                        return 0
            except Exception as e:
                print(f"❌ 다운로드 실패: {e}")
                return 0

    async def wait_for_completion_async(self, task_id: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession, max_attempts: int = 30) -> Optional[str]:
        """비동기 상태 대기"""
        for attempt in range(max_attempts):
            await asyncio.sleep(10)

            status_data = await self.check_status_async(task_id, semaphore, session)

            if status_data:
                task_status = status_data.get('task_status')

                if task_status == 'succeed':
                    return status_data['task_result']['videos'][0]['url']
                elif task_status == 'failed':
                    print(f"❌ Task {task_id} 실패!")
                    return None

        print(f"⏱️ Task {task_id} 타임아웃")
        return None
