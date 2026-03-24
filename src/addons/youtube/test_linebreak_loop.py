#!/usr/bin/env python3
"""
줄바꿈 정확도 자동 테스트 (92% 이상 달성까지 반복)
"""

import sys
import os
from pathlib import Path

# CommandCenter/src를 path에 추가
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from addons.youtube.line_break import line_break


def calculate_char(text: str) -> float:
    """문자 수 계산 (한글=1, 영어/숫자/공백=0.5)"""
    count = 0.0
    for char in text:
        if '가' <= char <= '힣':
            count += 1.0
        else:
            count += 0.5
    return count


def check_line_length(text: str) -> tuple[int, int, float]:
    """줄 길이 체크 (8~32자) - 쉼표/문장부호 줄바꿈 허용"""
    lines = text.strip().split('\n')
    valid_lines = 0
    invalid_lines = 0
    total_chars = 0.0
    
    for line in lines:
        if not line.strip():
            continue
        
        char_count = calculate_char(line)
        total_chars += char_count
        
        if 8 <= char_count <= 32:  # 쉼표/문장부호 줄바꿈 허용
            valid_lines += 1
        else:
            invalid_lines += 1
    
    total_lines = valid_lines + invalid_lines
    accuracy = (valid_lines / total_lines * 100) if total_lines > 0 else 0
    avg_chars = total_chars / total_lines if total_lines > 0 else 0
    
    return valid_lines, invalid_lines, accuracy, avg_chars


def test_once(test_text: str, test_num: int) -> tuple[bool, float, float]:
    """1회 테스트"""
    print(f"\n{'='*60}")
    print(f"테스트 {test_num}")
    print(f"{'='*60}")
    
    # 줄바꿈 실행
    result = line_break(test_text)
    
    # 결과 분석
    valid, invalid, accuracy, avg_chars = check_line_length(result)
    
    print(f"✅ 유효 줄: {valid}개")
    print(f"❌ 무효 줄: {invalid}개")
    print(f"📊 정확도: {accuracy:.1f}%")
    print(f"📏 평균 길이: {avg_chars:.1f}자")
    
    # 결과 일부 출력
    print(f"\n[결과 일부]")
    lines = result.strip().split('\n')[:10]
    for i, line in enumerate(lines, 1):
        char_count = calculate_char(line)
        status = "✅" if 8 <= char_count <= 18 else "❌"
        print(f"{status} {i}. ({char_count:.1f}자) {line}")
    
    passed = accuracy >= 92.0
    return passed, accuracy, avg_chars


def run_tests(test_text: str, max_iterations: int = 3):
    """자동 테스트 루프"""
    print("="*60)
    print("줄바꿈 정확도 자동 테스트")
    print("="*60)
    print(f"목표: 92% 이상")
    print(f"최대 반복: {max_iterations}회")
    print(f"테스트 텍스트: {len(test_text)}자")
    
    iteration = 0
    
    while iteration < max_iterations:
        iteration += 1
        
        # 5번 테스트
        results = []
        for i in range(1, 6):
            passed, accuracy, avg_chars = test_once(test_text, i)
            results.append((passed, accuracy, avg_chars))
        
        # 평균 계산
        avg_accuracy = sum(r[1] for r in results) / len(results)
        avg_length = sum(r[2] for r in results) / len(results)
        pass_count = sum(1 for r in results if r[0])
        
        print(f"\n{'='*60}")
        print(f"반복 {iteration} 결과")
        print(f"{'='*60}")
        print(f"📊 평균 정확도: {avg_accuracy:.1f}%")
        print(f"📏 평균 길이: {avg_length:.1f}자")
        print(f"✅ 통과: {pass_count}/5")
        
        if avg_accuracy >= 92.0:
            print(f"\n🎉 성공! 평균 정확도 {avg_accuracy:.1f}% 달성!")
            return True
        else:
            print(f"\n❌ 실패. 프롬프트 수정 후 재테스트 필요...")
            if iteration < max_iterations:
                print(f"→ 반복 {iteration + 1} 시작...")
    
    print(f"\n❌ 최대 반복 횟수 초과. 최종 정확도: {avg_accuracy:.1f}%")
    return False


if __name__ == "__main__":
    # 테스트 텍스트
    test_text = """하이닉스가 미친 듯이 날뛰고 있습니다. 이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데, 이 HBM은 AI칩에 반드시 필요한 칩입니다. 이 중에서도 하이닉스는 'HBM3E 12단' 제품을 세계 최초로 양산하는 데 성공한 반면, 경쟁사인 삼성전자는 아직까진 이 기술력이 부족한 상황입니다."""
    
    success = run_tests(test_text, max_iterations=3)
    sys.exit(0 if success else 1)
