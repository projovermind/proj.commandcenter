#!/usr/bin/env python3
"""
Kling Video Generator Addon
Discord 채널에서 대본을 입력받아 5초 영상 자동 생성

Features:
- 동기 처리: process_script() - 기존 순차 처리
- 비동기 병렬 처리: process_script_parallel() - 모든 분절 동시 처리
"""

import sys
from pathlib import Path

# CommandCenter/src를 sys.path에 추가
_src_dir = Path(__file__).resolve().parent.parent.parent
if str(_src_dir) not in sys.path:
    sys.path.insert(0, str(_src_dir))

# kling_video 디렉토리도 추가 (vendored jwt, aiohttp, discord 패키지용)
_addon_dir = str(Path(__file__).resolve().parent)
if _addon_dir not in sys.path:
    sys.path.insert(0, _addon_dir)

import time
import json
import os
import asyncio
import aiohttp
from typing import List, Dict, Optional

# utils 패키지 초기화 (Overmind src를 sys.path에 추가)
import utils  # noqa: F401

from .api_client import KlingAPIClient
from .prompt_generator import KlingPromptGenerator
from .character_manager import CharacterManager
from .script_processor import ScriptProcessor


class KlingVideoGenerator:
    def __init__(self):
        self.api = KlingAPIClient()
        self.prompt_gen = KlingPromptGenerator()
        self.characters = CharacterManager()
        self.script_proc = ScriptProcessor()

    # ============================================
    # 하위 모듈 위임 (하위 호환성)
    # ============================================

    def add_character(self, name: str, description: str = None, role: str = None) -> bool:
        return self.characters.add(name, description, role)

    def split_script(self, script: str, max_chars: int = 10000) -> List[str]:
        return self.script_proc.split_script(script, max_chars)

    def extract_prompts(self, script: str) -> List[str]:
        return self.script_proc.extract_prompts(script)

    def create_prompt_with_llm(self, segment: str) -> str:
        return self.prompt_gen.create_prompt_with_llm(segment)

    # ============================================
    # 프롬프트 모드
    # ============================================

    def process_prompt_mode(self, script: str) -> str:
        """프롬프트화 모드 처리 (분절 + 프롬프트 생성 + 파일 저장)"""
        segments = self.split_script(script, max_chars=10000)
        print(f"📝 {len(segments)}개 분절로 분할됨\n", flush=True)

        output_text = ""
        for i, seg in enumerate(segments, 1):
            prompt = self.create_prompt_with_llm(seg)
            output_text += f"{seg} [분절{i}: {prompt}] "

        output_dir = "/tmp/commandcenter/workspace"
        os.makedirs(output_dir, exist_ok=True)

        timestamp = int(time.time())
        filename = f"프롬프트포함대본_{timestamp}.txt"
        filepath = os.path.join(output_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(output_text.strip())

        print(f"✅ 파일 저장 완료: {filename}", flush=True)
        return filepath

    # ============================================
    # 동기 처리
    # ============================================

    def process_script(self, script: str, output_dir: str = "/tmp") -> List[Dict]:
        """대본 처리 메인 로직 (순차)"""
        segments = self.split_script(script, max_chars=200)
        results = []

        print(f"📝 {len(segments)}개 분절로 분할됨\n")

        for i, segment in enumerate(segments, 1):
            print(f"[{i}/{len(segments)}] {segment[:40]}...")

            prompt = self.create_prompt_with_llm(segment)
            print(f"  프롬프트: {prompt[:60]}...")

            task_id = self.api.create_video(prompt)
            if not task_id:
                continue

            print(f"  Task ID: {task_id}")

            for attempt in range(30):
                time.sleep(10)
                status_data = self.api.check_status(task_id)

                if status_data and status_data['task_status'] == 'succeed':
                    print(f"  ✅ 완료!")

                    video_url = status_data['task_result']['videos'][0]['url']
                    output_path = f"{output_dir}/kling_video_{i:02d}.mp4"
                    file_size = self.api.download_video(video_url, output_path)

                    print(f"  📥 {output_path} ({file_size:.2f} MB)")

                    results.append({
                        'index': i,
                        'segment': segment,
                        'prompt': prompt,
                        'task_id': task_id,
                        'file_path': output_path,
                        'file_size': file_size
                    })
                    break

                elif status_data and status_data['task_status'] == 'failed':
                    print(f"  ❌ 실패!")
                    break

        return results

    # ============================================
    # 비동기 병렬 처리
    # ============================================

    async def generate_video_async(self, segment: str, index: int, semaphore: asyncio.Semaphore, session: aiohttp.ClientSession, output_dir: str, retry_count: int = 1) -> Optional[Dict]:
        """단일 분절 영상 생성 (비동기)"""
        print(f"[{index}] 처리 시작: {segment[:40]}...")

        for attempt in range(retry_count + 1):
            try:
                # 1. 프롬프트 생성
                prompt = await self.prompt_gen.create_prompt_with_llm_async(segment, semaphore)
                print(f"[{index}] 프롬프트 생성 완료: {prompt[:60]}...")

                # 2. 영상 생성 요청
                task_id = await self.api.create_video_async(prompt, semaphore, session)
                if not task_id:
                    if attempt < retry_count:
                        print(f"[{index}] 재시도 {attempt + 1}/{retry_count}...")
                        await asyncio.sleep(2)
                        continue
                    return None

                print(f"[{index}] Task ID: {task_id}")

                # 3. 완료 대기
                video_url = await self.api.wait_for_completion_async(task_id, semaphore, session)
                if not video_url:
                    if attempt < retry_count:
                        print(f"[{index}] 재시도 {attempt + 1}/{retry_count}...")
                        await asyncio.sleep(2)
                        continue
                    return None

                print(f"[{index}] ✅ 영상 생성 완료!")

                # 4. 다운로드
                output_path = f"{output_dir}/kling_video_{index:02d}.mp4"
                file_size = await self.api.download_video_async(video_url, output_path, semaphore, session)

                print(f"[{index}] 📥 {output_path} ({file_size:.2f} MB)")

                return {
                    'index': index,
                    'segment': segment,
                    'prompt': prompt,
                    'task_id': task_id,
                    'file_path': output_path,
                    'file_size': file_size
                }

            except Exception as e:
                print(f"[{index}] ❌ 에러: {e}")
                if attempt < retry_count:
                    print(f"[{index}] 재시도 {attempt + 1}/{retry_count}...")
                    await asyncio.sleep(2)
                    continue
                return None

        return None

    async def process_script_parallel_async(self, script: str, output_dir: str = "/tmp", max_concurrent: int = 5, retry_count: int = 1) -> List[Dict]:
        """대본 병렬 처리 (비동기)"""
        segments = self.split_script(script, max_chars=35)
        print(f"📝 {len(segments)}개 분절로 분할됨 (병렬 처리 시작)\n")

        semaphore = asyncio.Semaphore(max_concurrent)

        async with aiohttp.ClientSession() as session:
            tasks = [
                self.generate_video_async(
                    segment=seg, index=i, semaphore=semaphore,
                    session=session, output_dir=output_dir, retry_count=retry_count
                )
                for i, seg in enumerate(segments, 1)
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)

        successful_results = [
            r for r in results
            if r is not None and not isinstance(r, Exception)
        ]

        failed_count = len(results) - len(successful_results)
        if failed_count > 0:
            print(f"\n⚠️ {failed_count}개 분절 처리 실패")

        successful_results.sort(key=lambda x: x['index'])
        return successful_results

    def process_script_parallel(self, script: str, output_dir: str = "/tmp", max_concurrent: int = 5, retry_count: int = 1) -> List[Dict]:
        """대본 병렬 처리 (동기 래퍼)"""
        return asyncio.run(
            self.process_script_parallel_async(
                script=script, output_dir=output_dir,
                max_concurrent=max_concurrent, retry_count=retry_count
            )
        )

    # ============================================
    # 프롬프트 기반 영상 생성
    # ============================================

    def process_prompts_only(self, prompts: List[str], output_dir: str = "/tmp", max_concurrent: int = 3, discord_channel: str = None) -> List[Dict]:
        """프롬프트만 받아서 영상 생성 (LLM 호출 없음)"""
        async def process_all():
            semaphore = asyncio.Semaphore(max_concurrent)
            async with aiohttp.ClientSession() as session:
                tasks = [
                    self._process_single_prompt(
                        index=i, prompt=prompt, semaphore=semaphore,
                        session=session, output_dir=output_dir, discord_channel=discord_channel
                    )
                    for i, prompt in enumerate(prompts, 1)
                ]
                return await asyncio.gather(*tasks, return_exceptions=True)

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

            output_path = f"{output_dir}/kling_video_{index:02d}.mp4"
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

    parser = argparse.ArgumentParser(description='Kling Video Generator')
    parser.add_argument('--mode', choices=['prompt', 'video', 'sync', 'parallel'], default='prompt',
                        help='처리 모드 (prompt=프롬프트화, video=영상생성, sync=순차, parallel=병렬)')
    parser.add_argument('--max-concurrent', type=int, default=3,
                        help='최대 동시 요청 수 (병렬 모드만)')
    parser.add_argument('--script', type=str, default=None,
                        help='대본 텍스트 (직접 입력)')
    parser.add_argument('--discord-channel', type=str, default='1477360698043531316',
                        help='Discord 채널 ID')
    args = parser.parse_args()

    generator = KlingVideoGenerator()

    # 스크립트 소스 결정
    if args.script:
        script = args.script
    else:
        script = """
        하이닉스가 미친 듯이 날뛰고 있습니다.
        HBM은 AI 돌릴 때 반드시 필요한 메모리입니다.
        하이닉스가 HBM 물량을 독점 공급하고 있습니다.
        """

    # 캐릭터 추가 명령어 처리
    if script.strip().startswith("$캐릭터추가"):
        parts = script.strip().split(maxsplit=1)
        if len(parts) >= 2:
            char_name = parts[1].strip()
            generator.add_character(char_name)

            char_data = generator.characters.characters.get(char_name, {})
            output = {
                "status": "character_added",
                "name": char_name,
                "description": char_data.get("description", ""),
                "role": char_data.get("role", ""),
                "discord_channel": args.discord_channel
            }

            print(f"✅ 캐릭터 추가 완료: {char_name}")
            print(f"   설명: {char_data.get('description', '')}")
            print(f"   역할: {char_data.get('role', '')}")
            print(f"\n=== DISCORD_SEND ===")
            print(json.dumps(output, ensure_ascii=False))
            return
        else:
            print("❌ 사용법: $캐릭터추가 [캐릭터이름]")
            return

    print(f"🚀 모드: {args.mode.upper()}")
    print(f"📝 대본 길이: {len(script)}자")
    print()

    # 모드별 처리
    if args.mode == 'prompt':
        segments = generator.split_script(script, max_chars=10000)
        print(f"📝 {len(segments)}개 분절로 분할됨\n")

        output_text = ""
        for i, seg in enumerate(segments, 1):
            prompt = generator.create_prompt_with_llm(seg)
            output_text += f"{seg} [분절{i}: {prompt}]\n\n"

        output_dir = "/tmp/commandcenter/workspace"
        os.makedirs(output_dir, exist_ok=True)

        timestamp = int(time.time())
        filename = f"프롬프트포함대본_{timestamp}.txt"
        filepath = os.path.join(output_dir, filename)

        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(output_text.strip())

        print(f"✅ 파일 저장 완료: {filename}", flush=True)
        print("\n=== 프롬프트 포함 대본 ===")
        print(output_text.strip())

        output = {
            "status": "prompt_ready",
            "file_path": filepath,
            "segment_count": len(segments),
            "discord_channel": args.discord_channel
        }
        print(f"\n=== DISCORD_SEND ===")
        print(json.dumps(output, ensure_ascii=False))

    elif args.mode == 'video':
        print(f"💬 Discord 채널: {args.discord_channel}")
        print(f"⚙️  최대 동시 요청: {args.max_concurrent}")
        print()

        prompts = generator.extract_prompts(script)
        print(f"📝 {len(prompts)}개 프롬프트 추출 완료\n")

        results = generator.process_prompts_only(
            prompts=prompts, output_dir="/tmp",
            max_concurrent=args.max_concurrent, discord_channel=args.discord_channel
        )

        for r in results:
            if r and isinstance(r, dict) and r.get('file_path') and os.path.exists(r['file_path']):
                print(f"\n📤 Discord로 전송 중: 분절 {r['index']}")
                output = {
                    "status": "video_ready",
                    "index": r['index'],
                    "file_path": r['file_path'],
                    "segment": r.get('segment', '')[:50],
                    "discord_channel": args.discord_channel
                }
                print(f"\n=== DISCORD_SEND ===")
                print(json.dumps(output, ensure_ascii=False))

        print(f"\n🎉 {len([r for r in results if r and isinstance(r, dict)])}개 영상 생성 완료!")

    elif args.mode == 'sync':
        print(f"⚙️  최대 동시 요청: {args.max_concurrent}")
        print(f"💬 Discord 채널: {args.discord_channel}")
        print()

        results = generator.process_script(script, output_dir="/tmp")

        for r in results:
            if r.get('file_path') and os.path.exists(r['file_path']):
                print(f"\n📤 Discord로 전송 중: 분절 {r['index']}")
                output = {
                    "status": "video_ready",
                    "index": r['index'],
                    "file_path": r['file_path'],
                    "segment": r.get('segment', '')[:50],
                    "discord_channel": args.discord_channel
                }
                print(f"\n=== DISCORD_SEND ===")
                print(json.dumps(output, ensure_ascii=False))

        print(f"\n🎉 {len(results)}개 영상 생성 완료!")

    elif args.mode == 'parallel':
        print(f"⚙️  최대 동시 요청: {args.max_concurrent}")
        print(f"💬 Discord 채널: {args.discord_channel}")
        print()

        results = generator.process_script_parallel(script, output_dir="/tmp", max_concurrent=args.max_concurrent)

        for r in results:
            if r.get('file_path') and os.path.exists(r['file_path']):
                print(f"\n📤 Discord로 전송 중: 분절 {r['index']}")
                output = {
                    "status": "video_ready",
                    "index": r['index'],
                    "file_path": r['file_path'],
                    "segment": r.get('segment', '')[:50],
                    "discord_channel": args.discord_channel
                }
                print(f"\n=== DISCORD_SEND ===")
                print(json.dumps(output, ensure_ascii=False))

        print(f"\n🎉 {len(results)}개 영상 생성 완료!")


if __name__ == '__main__':
    main()
