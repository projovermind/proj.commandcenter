"""
Runway ML API Client
Runway Gen-3 Alpha API 통신 (비동기)
"""

import os
import sys
import time
import asyncio
import aiohttp
from pathlib import Path
from typing import Dict, Optional

# CommandCenter/src를 path에 추가
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401

# 환경 변수에서 API 키 로드
def _load_env_file(filepath: str):
    if os.path.exists(filepath):
        with open(filepath, 'r') as f:
            for line in f:
                line = line.strip()
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    value = value.strip('"\'')
                    os.environ[key] = value

_load_env_file(str(utils.OVERMIND_ROOT / '.env'))

RUNWAY_API_KEY = os.getenv('RUNWAY_API_KEY')
RUNWAY_BASE_URL = "https://api.dev.runwayml.com"


class RunwayAPIClient:
    def __init__(self, api_key: str = None):
        self.api_key = api_key or RUNWAY_API_KEY
        if not self.api_key:
            raise ValueError("RUNWAY_API_KEY가 설정되지 않았습니다.")

        self.base_url = RUNWAY_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "X-Runway-Version": "2024-11-06"
        }

    async def create_video_async(self, prompt: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession, duration: int = 4) -> Optional[str]:
        """비동기 영상 생성 요청 (text-to-video)"""
        async with semaphore:
            url = f"{self.base_url}/v1/text_to_video"

            data = {
                "model": "veo3",
                "promptText": prompt,
                "ratio": "1280:1280",
                "duration": duration
            }

            try:
                async with session.post(url, json=data, headers=self.headers, timeout=aiohttp.ClientTimeout(total=30)) as resp:
                    result = await resp.json()

                    if resp.status == 200 and 'id' in result:
                        return result['id']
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
            url = f"{self.base_url}/v1/tasks/{task_id}"

            try:
                async with session.get(url, headers=self.headers, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    result = await resp.json()

                    if resp.status == 200:
                        status = result.get('status')

                        if status == 'SUCCEEDED':
                            videos = result.get('output', [])
                            if videos:
                                return {
                                    'status': 'completed',
                                    'video_url': videos[0]
                                }
                        elif status == 'FAILED':
                            return {
                                'status': 'failed',
                                'error': result.get('error', 'Unknown error')
                            }

                        return {'status': status.lower()}
                    else:
                        return None

            except Exception:
                return None

    async def wait_for_completion_async(self, task_id: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession, max_wait: int = 300, poll_interval: int = 5) -> Optional[str]:
        """완료 대기"""
        start_time = time.time()

        while time.time() - start_time < max_wait:
            result = await self.check_status_async(task_id, semaphore, session)

            if result:
                status = result.get('status')

                if status == 'completed':
                    return result.get('video_url')
                elif status == 'failed':
                    print(f"❌ 영상 생성 실패: {result.get('error')}")
                    return None

            await asyncio.sleep(poll_interval)

        print(f"❌ 타임아웃: {max_wait}초 내에 완료되지 않음")
        return None

    async def download_video_async(self, url: str, output_path: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession) -> float:
        """비동기 영상 다운로드"""
        async with semaphore:
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=60)) as resp:
                    if resp.status == 200:
                        content = await resp.read()

                        with open(output_path, 'wb') as f:
                            f.write(content)

                        return len(content) / (1024 * 1024)  # MB
                    else:
                        return 0.0

            except Exception as e:
                print(f"❌ 다운로드 실패: {e}")
                return 0.0
