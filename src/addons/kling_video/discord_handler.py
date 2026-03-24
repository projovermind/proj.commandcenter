#!/usr/bin/env python3
"""
Kling Video Generator - Discord Handler
Discord 채널에서 대본을 받아 브라우저 자동화로 영상 생성
"""

import json
import os
import sys
import logging
from pathlib import Path
from datetime import datetime

# 로그 설정
log_dir = "/tmp/kling_logs"
os.makedirs(log_dir, exist_ok=True)
log_file = os.path.join(log_dir, f"discord_handler_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log")

logging.basicConfig(
    level=logging.INFO,
    format='[%(asctime)s] %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(log_file, encoding='utf-8'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

logger.info("=" * 60)
logger.info("Kling Video Discord Handler 시작")
logger.info(f"로그 파일: {log_file}")
logger.info("=" * 60)

# PYTHONPATH 설정 -- CommandCenter/src
_src_dir = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(_src_dir))

from typing import Dict, List
from addons.kling_video.browser_automation import run_pipeline

# Discord 타겟 채널
DISCORD_VIDEO_CHANNEL = "1477360698043531316"  # 영상-소스-제작


class DiscordHandler:
    def __init__(self):
        logger.info("DiscordHandler 초기화 중...")
        self.target_channel_id = "1477360698043531316"
        logger.info("DiscordHandler 초기화 완료")

    def auto_generate(self, script: str) -> Dict:
        """브라우저 자동화로 영상 생성 (대기 없이 연속 생성)"""
        import asyncio

        logger.info(f"영상 생성 시작...({len(script)}자)")
        self._send_log_to_discord("🌐 **브라우저 영상 생성 시작...**")

        try:
            success_count = asyncio.run(run_pipeline(script, headless=False))

            if not success_count:
                error_msg = "영상 생성 요청 실패"
                logger.error(error_msg)
                self._send_error_to_discord(error_msg, "브라우저 로그를 확인해주세요.")
                return {"action": "error", "message": f"❌ {error_msg}"}

            msg = f"🎬 **{success_count}개 영상 생성 요청 완료!**\n에셋 페이지에서 완성 후 다운로드하세요."
            logger.info(msg)
            self._send_log_to_discord(msg)

            return {
                "action": "videos_generating",
                "generated": success_count,
                "discord_channel": DISCORD_VIDEO_CHANNEL,
                "message": msg
            }

        except Exception as e:
            error_msg = f"오류: {e}"
            logger.exception(error_msg)
            self._send_error_to_discord(error_msg)
            return {"action": "error", "message": f"❌ {error_msg}"}

    def _send_error_to_discord(self, error_msg: str, details: str = ""):
        """실패 로그를 Discord 채널로 전송"""
        logger.error(f"Discord로 에러 전송: {error_msg}")
        output = {
            "status": "error",
            "discord_channel": self.target_channel_id,
            "message": f"❌ **영상 생성 실패**\n\n**에러:** {error_msg}\n\n{details}"
        }
        print(f"\n=== DISCORD_ERROR ===")
        print(json.dumps(output, ensure_ascii=False))

    def _send_log_to_discord(self, log_msg: str):
        """실행 로그를 Discord 채널로 전송"""
        output = {
            "status": "log",
            "discord_channel": self.target_channel_id,
            "message": log_msg
        }
        print(f"\n=== DISCORD_LOG ===")
        print(json.dumps(output, ensure_ascii=False))

    def handle_message(self, message: str, attachments: List[Dict] = None) -> Dict:
        """Discord 메시지 처리"""
        logger.info(f"메시지 처리 시작: {message[:50]}...")

        import requests

        script = None

        # "$영상" 명령어
        if message.startswith("$영상"):
            script = message.replace("$영상", "").strip()
        # 100자 이상 자동 감지
        elif len(message) >= 100:
            script = message

        # 파일 첨부 확인
        if attachments:
            logger.info(f"파일 첨부 확인 중: {len(attachments)}개")
            for att in attachments:
                if att.get('filename', '').endswith('.txt'):
                    url = att.get('url')
                    if url:
                        try:
                            logger.info(f"파일 다운로드 시작: {att.get('filename')}")
                            response = requests.get(url, timeout=10)
                            response.encoding = 'utf-8'
                            script = response.text
                            logger.info(f"파일 다운로드 완료: {att.get('filename')} ({len(script)}자)")
                            self._send_log_to_discord(f"📄 **파일 다운로드 완료:** {att.get('filename')} ({len(script)}자)")
                        except Exception as e:
                            error_msg = f"파일 다운로드 실패: {e}"
                            logger.error(error_msg)
                            self._send_error_to_discord(error_msg)
                            return {"action": "error", "message": f"❌ {error_msg}"}

        # 영상 생성
        if message.startswith("$영상") or len(message) >= 100:
            if not script:
                error_msg = "대본을 입력해주세요."
                logger.error(error_msg)
                self._send_error_to_discord(error_msg, "사용법: `$영상 [대본]` 또는 파일 첨부")
                return {
                    "action": "error",
                    "message": f"❌ {error_msg}\n사용법: `$영상 [대본]` 또는 파일 첨부"
                }

            logger.info("영상 생성 모드 시작")
            self._send_log_to_discord("🎬 **영상 생성 시작...**")
            return self.auto_generate(script)

        logger.info("메시지 무시")
        return {"action": "ignore"}


# 실행
if __name__ == '__main__':
    handler = DiscordHandler()

    if len(sys.argv) > 1:
        script = " ".join(sys.argv[1:])
        result = handler.auto_generate(script)
        print(f"\n{result['message']}")

        output = {
            "status": "success" if result["action"] != "error" else "error",
            "generated": result.get("generated", 0)
        }
        print("\n=== JSON_OUTPUT ===")
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        print("사용법: python discord_handler.py [대본]")
