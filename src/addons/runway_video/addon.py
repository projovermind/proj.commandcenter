#!/usr/bin/env python3
"""
Runway ML Video Generator
Runway Gen-3 Alpha API를 사용한 텍스트→영상 생성
"""

import os
import sys
import json
import re
import asyncio
import aiohttp
from pathlib import Path
from typing import List, Dict, Optional

# CommandCenter/src를 path에 추가
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401
from utils.prompt_loader import get_prompt

from .api_client import RunwayAPIClient


class RunwayVideoGenerator:
    def __init__(self, api_key: str = None):
        self.api = RunwayAPIClient(api_key)

    def generate_prompt_with_llm(self, text: str) -> str:
        """Sonnet으로 텍스트 분석 후 적절한 스타크래프트 프롬프트 생성"""
        from utils.llm_client import call_llm, LLMModel

        system_prompt = get_prompt("runway_video", "starcraft_system")
        user_prompt = f"텍스트: {text}\n\n프롬프트:"

        try:
            response = call_llm(
                user_prompt=user_prompt,
                system=system_prompt,
                model=LLMModel.REPORT
            )
            return response.strip()
        except Exception as e:
            print(f"Sonnet 프롬프트 생성 실패: {e}")
            return "StarCraft Remastered gameplay screenshot, isometric game camera, no text or UI clutter"

    def extract_prompts(self, script: str) -> List[str]:
        """프롬프트 포함 대본에서 프롬프트만 추출"""
        prompts = re.findall(r'\[분절\d+: ([^\]]+)\]', script)
        return prompts

    def process_prompts_only(self, prompts: List[str], output_dir: str = "/tmp", max_concurrent: int = 1, discord_channel: str = None) -> List[Dict]:
        """프롬프트만 받아서 영상 생성 (순차 처리)"""

        async def process_all():
            semaphore = asyncio.Semaphore(1)

            async with aiohttp.ClientSession() as session:
                results = []
                for i, prompt in enumerate(prompts, 1):
                    result = await self._process_single_prompt(
                        index=i, prompt=prompt, semaphore=semaphore,
                        session=session, output_dir=output_dir, discord_channel=discord_channel
                    )
                    if result:
                        results.append(result)
                return results

        results = asyncio.run(process_all())
        return [r for r in results if r and isinstance(r, dict)]

    async def _process_single_prompt(self, index: int, prompt: str, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession, output_dir: str, discord_channel: str = None) -> Optional[Dict]:
        """단일 프롬프트 처리"""
        print(f"[{index}] 프롬프트: {prompt[:60]}...")

        try:
            task_id = await self.api.create_video_async(prompt, semaphore, session)
            if not task_id:
                print(f"[{index}] ❌ 영상 생성 요청 실패")
                return None

            print(f"[{index}] Task ID: {task_id}")

            video_url = await self.api.wait_for_completion_async(task_id, semaphore, session)
            if not video_url:
                print(f"[{index}] ❌ 영상 생성 실패")
                return None

            print(f"[{index}] ✅ 영상 생성 완료!")

            output_path = f"{output_dir}/runway_video_{index:02d}.mp4"
            file_size = await self.api.download_video_async(video_url, output_path, semaphore, session)

            print(f"[{index}] 📥 {output_path} ({file_size:.2f} MB)")

            if discord_channel:
                print(f"[{index}] 📤 Discord로 전송 중...")
                output = {
                    "status": "video_ready",
                    "index": index,
                    "file_path": output_path,
                    "prompt": prompt[:50],
                    "discord_channel": discord_channel
                }
                print(f"\n=== DISCORD_SEND ===")
                print(json.dumps(output, ensure_ascii=False))

            return {
                'index': index,
                'prompt': prompt,
                'task_id': task_id,
                'file_path': output_path,
                'file_size': file_size
            }

        except Exception as e:
            print(f"[{index}] ❌ 에러: {e}")
            return None


def main():
    """테스트 실행"""
    import argparse

    parser = argparse.ArgumentParser(description='Runway Video Generator')
    parser.add_argument('--mode', choices=['video'], default='video')
    parser.add_argument('--max-concurrent', type=int, default=1)
    parser.add_argument('--discord-channel', type=str, default="1477360698043531316")
    parser.add_argument('--script', type=str, help='대본 또는 프롬프트 포함 대본')

    args = parser.parse_args()

    script = args.script or ""
    if not script and sys.stdin.isatty():
        print("사용법: python addon.py --script '대본'")
        sys.exit(1)

    generator = RunwayVideoGenerator()

    print("🚀 모드: VIDEO (Runway ML Gen-3)")
    print(f"📝 대본 길이: {len(script)}자")
    print(f"💬 Discord 채널: {args.discord_channel}")
    print(f"⚙️  최대 동시 요청: {args.max_concurrent}")
    print()

    prompts = generator.extract_prompts(script)
    print(f"📝 {len(prompts)}개 프롬프트 추출 완료\n")

    results = generator.process_prompts_only(
        prompts=prompts, output_dir="/tmp",
        max_concurrent=args.max_concurrent, discord_channel=args.discord_channel
    )

    print(f"\n🎉 {len(results)}개 영상 생성 완료!")


if __name__ == '__main__':
    main()
