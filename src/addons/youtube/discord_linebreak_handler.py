#!/usr/bin/env python3
"""
Discord 줄바꿈 봇 핸들러
채널 1477166130043949118에서 대본을 받으면 자동 줄바꿈
"""

import sys
import re
from pathlib import Path

# CommandCenter src를 path에 추가
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from addons.youtube.line_break import line_break


def process_discord_message(message: str) -> str:
    """
    Discord 메시지 처리
    
    Args:
        message: Discord 메시지 (명령어 + 텍스트)
        
    Returns:
        줄바꿈된 텍스트
    """
    # 명령어 패턴: $줄바꿈 [텍스트] 또는 그냥 텍스트
    if message.startswith("$줄바꿈 "):
        text = message[5:].strip()
    else:
        text = message.strip()
    
    # 빈 메시지면 무시
    if not text:
        return ""
    
    # 줄바꿈 처리
    result = line_break(text)
    
    return result


def main():
    """테스트"""
    # 테스트 메시지
    test_messages = [
        "$줄바꿈 하이닉스가 미친 듯이 날뛰고 있습니다.",
        "하이닉스가 미친 듯이 날뛰고 있습니다. 이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데,",
    ]
    
    for msg in test_messages:
        print("=" * 50)
        print(f"입력: {msg}")
        print("-" * 50)
        result = process_discord_message(msg)
        print(result)
        print()


if __name__ == "__main__":
    main()
