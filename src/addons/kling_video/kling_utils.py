"""
Kling AI 유틸리티 - 상수 및 헬퍼 함수

browser_automation.py에서 분리된 모듈.
상수(URL, 인증, 경로)와 텍스트 처리 유틸리티를 포함.
"""

import re
import unicodedata
from pathlib import Path
from typing import List, Dict


# ============================================
# 설정
# ============================================
KLING_OMNI_URL = "https://app.klingai.com/global/omni/new?ac=1"
KLING_ASSETS_URL = "https://app.klingai.com/global/user-assets/materials?ac=1"
KLING_MAIN_URL = "https://app.klingai.com/global"

DOWNLOAD_DIR = Path.home() / "Downloads" / "kling_videos"
DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)

# Google OAuth
GOOGLE_EMAIL = "proj.overmind@gmail.com"
GOOGLE_PASSWORD = "rhsslWldhk1212!!"

# Discord
VIDEO_CHANNEL_ID = 1477360698043531316  # #영상-소스-제작


# ============================================
# 유틸리티 함수
# ============================================

def count_kling_chars(text: str) -> float:
    """
    Kling 기준 글자수 계산
    - 한글 1자 = 1
    - 영문/숫자/띄어쓰기 = 0.5
    - 특수문자 = 0
    """
    total = 0.0
    for ch in text:
        if ch == '@':
            # @ 자체는 카운트 안함 (캐릭터 태그)
            continue
        cat = unicodedata.category(ch)
        if '\uac00' <= ch <= '\ud7a3' or '\u3131' <= ch <= '\u318e':
            # 한글 (완성형 + 자모)
            total += 1.0
        elif ch.isalnum() or ch == ' ':
            # 영문/숫자/띄어쓰기
            total += 0.5
        # 특수문자는 0
    return total


def parse_prompt_with_characters(prompt: str) -> List[Dict]:
    """
    프롬프트에서 @캐릭터 부분을 분리

    입력: "A warrior stands @빨강마린 holding a sword @파랑마린 attacks"
    출력: [
        {"type": "text", "content": "A warrior stands "},
        {"type": "character", "name": "빨강마린"},
        {"type": "text", "content": " holding a sword "},
        {"type": "character", "name": "파랑마린"},
        {"type": "text", "content": " attacks"}
    ]
    """
    parts = []
    # @캐릭터명 패턴 (한글/영문/숫자/언더스코어)
    pattern = re.compile(r'@([\w가-힣]+)')
    last_end = 0

    for match in pattern.finditer(prompt):
        # @ 앞 텍스트
        if match.start() > last_end:
            text_before = prompt[last_end:match.start()]
            if text_before:
                parts.append({"type": "text", "content": text_before})

        # 캐릭터
        parts.append({"type": "character", "name": match.group(1)})
        last_end = match.end()

    # 마지막 남은 텍스트
    if last_end < len(prompt):
        remaining = prompt[last_end:]
        if remaining:
            parts.append({"type": "text", "content": remaining})

    # @가 없으면 전체가 텍스트
    if not parts:
        parts.append({"type": "text", "content": prompt})

    return parts
