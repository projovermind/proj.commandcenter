#!/usr/bin/env python3
"""
줄바꿈 처리 - 완전 규칙 기반 (100% 일관성)
"""

from addons.youtube.line_break_rule_based import line_break_rule_based


def line_break(text: str, model: str = None) -> str:
    """
    텍스트 줄바꿈 처리 (규칙 기반)
    
    Args:
        text: 원본 텍스트
        model: 무시됨 (호환성 유지)
        
    Returns:
        줄바꿈된 텍스트
    """
    return line_break_rule_based(text)


if __name__ == "__main__":
    # 테스트
    input_text = "하이닉스가 미친 듯이 날뛰고 있습니다."
    result = line_break(input_text)
    print(result)
