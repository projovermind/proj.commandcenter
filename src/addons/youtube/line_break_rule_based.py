#!/usr/bin/env python3
"""
줄바꿈 처리 로직 v10 - calculate_char() 사용
목표: 95% 이상 일치율
"""
import re


def calculate_char(text: str) -> float:
    """문자 수 계산 (한글=1, 영어/숫자/공백=0.5, 문장부호=0)"""
    count = 0.0
    for char in text:
        if '가' <= char <= '힣':
            count += 1.0
        elif char in '.,!?':
            count += 0.0
        else:
            count += 0.5
    return count


def line_break_rule_based(text: str) -> str:
    """줄바꿈 메인 함수 v10"""
    # 부사구 보존
    text = text.replace("미친 듯이", "미친듯이")

    # 자연스러운 조사 및 어미 리스트
    natural_breaks = ('은', '는', '이', '가', '을', '를', '고', '며', '면', '에', '서', '로',
                      '과', '와', '만', '도', '까지', '부터', '데')

    result_lines = []

    # 기존 줄바꿈 유지
    paragraphs = text.split('\n')

    for paragraph in paragraphs:
        if not paragraph.strip():
            result_lines.append("")
            continue

        words = paragraph.split(' ')
        current_line = ""

        for word in words:
            if not current_line:
                current_line = word
                continue

            test_line = current_line + " " + word
            test_len = calculate_char(test_line)

            # 문장부호 기준 분할
            if current_line.endswith(',') or current_line.endswith('.') or \
               current_line.endswith('?') or current_line.endswith('!'):
                result_lines.append(current_line)
                current_line = word
                continue

            # 의존 명사 패턴 보존
            if word in ['이유는', '때문에', '상황입니다.', '겁니다.']:
                current_line = test_line
                if current_line.endswith(','):
                    result_lines.append(current_line)
                    current_line = ""
                continue

            # 8자 이상 체크
            if calculate_char(current_line) >= 8:
                # 괄호나 따옴표 열린 상태
                if current_line.count("'") % 2 != 0 or current_line.count('"') % 2 != 0:
                    current_line = test_line
                    continue

                # 조사/어미로 끝나는지 확인 (current_line 기준)
                is_natural = any(current_line.endswith(suffix) for suffix in natural_breaks)
                current_len = calculate_char(current_line)

                # 20자 초과 or (조사로 끝남 + test_line 11자 이상)
                if test_len > 20 or (is_natural and test_len >= 11):
                    # 문장부호로 끝나는 짧은 단어면 22자까지 허용
                    if (word.endswith(',') or word.endswith('.')) and test_len <= 22:
                        current_line = test_line
                        result_lines.append(current_line)
                        current_line = ""
                    else:
                        result_lines.append(current_line)
                        current_line = word
                    continue

            current_line = test_line

        if current_line:
            result_lines.append(current_line)

    # 12자 미만 병합 (20자 이하 범위 내에서)
    merged = []
    for line in result_lines:
        if not line.strip():
            merged.append("")  # 빈 줄도 유지
            continue

        line_len = calculate_char(line)

        if line_len < 12 and merged and merged[-1].strip():  # 앞줄이 빈 줄이 아닐 때만
            prev_line = merged[-1]
            merged_line = prev_line + " " + line
            merged_len = calculate_char(merged_line)

            # 20자 이하면 병합
            if merged_len <= 20:
                merged[-1] = merged_line
            else:
                merged.append(line)
        else:
            merged.append(line)

    return '\n'.join(merged)


if __name__ == "__main__":
    # 테스트
    test_text = "이 중에서도 하이닉스는 'HBM3E 12단' 제품을 세계 최초로 양산하는 데 성공한 반면, 경쟁사인 삼성전자는"

    result = line_break_rule_based(test_text)
    print("=== 결과 ===")
    print(result)
    print()

    # 줄별 길이 확인
    for i, line in enumerate(result.split('\n'), 1):
        char_count = calculate_char(line)
        status = "✅" if 8 <= char_count <= 20 else "⚠️" if char_count < 8 else "❌"
        print(f"{status} {i}. ({char_count:.1f}자) {line}")
