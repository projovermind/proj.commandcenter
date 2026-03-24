"""
Line Break Agent - 의미 기반 줄바꿈 에이전트

쇼츠 자막용 텍스트를 21자 제한에 맞춰 의미 단위로 줄바꿈합니다.
"""

import re
from typing import List


class LineBreakAgent:
    """의미 기반 줄바꿈 에이전트"""

    def __init__(self, max_length: int = 21):
        """
        Args:
            max_length: 최대 길이 (기본 21자)
        """
        self.max_length = max_length

        # 줄바꿈 우선순위 (높을수록 좋은 분할점)
        self.break_priority = {
            # 부사/연결어 (가장 좋은 분할점)
            '그리고': 10, '또': 10, '또한': 10, '그런데': 10,
            '하지만': 10, '그래서': 10, '따라서': 10, '왜냐하면': 10,

            # 조사 뒤 (좋은 분할점)
            '은': 8, '는': 8, '이': 8, '가': 8,
            '을': 8, '를': 8, '에': 8, '와': 8, '과': 8,
            '부터': 8, '까지': 8, '에서': 8, '으로': 8, '로': 8,

            # 어미 뒤 (중간)
            '다': 6, '니다': 6, '는데': 6, '으며': 6,
            '고': 5, '며': 5,

            # 구두점 뒤
            '.': 9, ',': 7, '!': 9, '?': 9,
        }

    def process(self, text: str) -> str:
        """
        텍스트를 의미 단위로 줄바꿈

        Args:
            text: 입력 텍스트

        Returns:
            줄바꿈된 텍스트
        """
        # 1. 문장 단위 분리
        sentences = self._split_sentences(text)

        result_lines = []
        for sentence in sentences:
            # 2. 문장이 21자 이하면 그대로
            if self._get_length(sentence) <= self.max_length:
                result_lines.append(sentence)
                continue

            # 3. 21자 초과 시 의미 기반 분할
            split_lines = self._split_by_meaning(sentence)
            result_lines.extend(split_lines)

        return '\n'.join(result_lines)

    def _split_sentences(self, text: str) -> List[str]:
        """문장 단위 분리 (마침표 기준)"""
        # 마침표, 느낌표, 물음표 뒤에서 분리
        sentences = re.split(r'([.!?]\s*)', text)

        # 분리된 구두점을 다시 붙임
        result = []
        for i in range(0, len(sentences) - 1, 2):
            if i + 1 < len(sentences):
                result.append(sentences[i] + sentences[i + 1])
            else:
                result.append(sentences[i])

        # 마지막 문장 처리
        if len(sentences) % 2 == 1:
            result.append(sentences[-1])

        # 빈 문장 제거
        result = [s.strip() for s in result if s.strip()]

        return result

    def _split_by_meaning(self, sentence: str) -> List[str]:
        """의미 단위로 문장 분할"""
        # 어절 단위 분리
        words = sentence.split()

        lines = []
        current_line = []

        for word in words:
            # 현재 라인에 단어 추가 시 길이 체크
            test_line = ' '.join(current_line + [word])

            if self._get_length(test_line) <= self.max_length:
                # 21자 이하면 추가
                current_line.append(word)
            else:
                # 21자 초과면 분할점 찾기
                if current_line:
                    # 이전 라인 저장
                    lines.append(' '.join(current_line))
                    current_line = []

                # 현재 단어도 21자 넘으면 더 세분화
                if self._get_length(word) > self.max_length:
                    # 단어 내 분할 (조사/어미 기준)
                    sub_parts = self._split_word(word)
                    lines.extend(sub_parts)
                else:
                    current_line.append(word)

        # 마지막 라인
        if current_line:
            lines.append(' '.join(current_line))

        # 다시 검사: 여전히 21자 넘는 라인이 있으면 재분할
        final_lines = []
        for line in lines:
            if self._get_length(line) > self.max_length:
                # 더 세분화
                final_lines.extend(self._force_split(line))
            else:
                final_lines.append(line)

        return final_lines

    def _split_word(self, word: str) -> List[str]:
        """단어 내 분할 (조사/어미 기준)"""
        # 조사/어미 위치 찾기
        best_split = None
        best_score = -1

        for i in range(1, len(word)):
            # 뒷부분이 조사/어미인지 확인
            suffix = word[i:]
            for key, score in self.break_priority.items():
                if suffix.startswith(key):
                    # 분할점 점수 계산
                    left_len = self._get_length(word[:i])
                    right_len = self._get_length(suffix)

                    # 양쪽 모두 21자 이하면 좋은 분할
                    if left_len <= self.max_length and right_len <= self.max_length:
                        if score > best_score:
                            best_score = score
                            best_split = i
                            break

        if best_split:
            return [word[:best_split], word[best_split:]]
        else:
            # 분할점 없으면 강제 분할
            return self._force_split(word)

    def _force_split(self, text: str) -> List[str]:
        """강제 분할 (21자 기준)"""
        lines = []
        remaining = text

        while self._get_length(remaining) > self.max_length:
            # 21자 위치 찾기
            split_pos = self._find_split_position(remaining, self.max_length)

            lines.append(remaining[:split_pos].strip())
            remaining = remaining[split_pos:].strip()

        if remaining:
            lines.append(remaining)

        return lines

    def _find_split_position(self, text: str, target_length: int) -> int:
        """자연스러운 분할 위치 찾기"""
        # 21자 부근에서 가장 좋은 분할점 찾기
        best_pos = target_length
        best_score = -1

        # 21자 전후 5자 범위에서 탐색
        for offset in range(-5, 5):
            pos = target_length + offset
            if pos <= 0 or pos >= len(text):
                continue

            # 해당 위치의 문자 확인
            if pos < len(text):
                char = text[pos]

                # 공백이면 최우선
                if char == ' ':
                    return pos

                # 구두점이면 높은 점수
                if char in '.!?,':
                    if 9 > best_score:
                        best_score = 9
                        best_pos = pos + 1  # 구두점 포함

        return min(best_pos, len(text))

    def _get_length(self, text: str) -> int:
        """
        텍스트 길이 계산

        한글: 1자
        영어/숫자/공백/점: 0.5자
        """
        length = 0
        for char in text:
            if self._is_korean(char):
                length += 1
            else:
                # 영어/숫자/공백/점 = 0.5자
                length += 0.5

        return int(length)

    def _is_korean(self, char: str) -> bool:
        """한글 여부 확인"""
        return '가' <= char <= '힣'


def process_shorts_script(text: str, max_length: int = 21) -> str:
    """쇼츠 대본 줄바꿈 처리 (편의 함수)"""
    agent = LineBreakAgent(max_length)
    return agent.process(text)


if __name__ == "__main__":
    # 테스트
    test_cases = [
        "하이닉스가 미친 듯이 날뛰고 있습니다.",
        "이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데, HBM은 AI 돌릴 때 반드시 필요한 메모리라고만 알고 계시면 됩니다.",
        "현재 하이닉스의 주가수익비율, 즉 PER은 20배에서 25배 수준으로, 메모리 기업 역사상 최고점의 밸류에이션을 받고 있습니다.",
    ]

    agent = LineBreakAgent(max_length=21)

    print("=" * 50)
    for i, test in enumerate(test_cases, 1):
        print(f"\n[테스트 {i}]")
        print(f"원본 ({len(test)}자):")
        print(test)
        print(f"\n결과:")
        result = agent.process(test)
        print(result)
        print()
        for line in result.split('\n'):
            print(f"  [{agent._get_length(line):2d}자] {line}")
        print("=" * 50)
