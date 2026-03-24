"""
Line Break Agent - OpenClaw LLM 기반 의미 단위 줄바꿈

OpenClaw의 GLM-4.7-Flash를 사용한 정확한 의미 단위 분할
"""

import re
import json
from typing import List, Tuple, Optional


class LineBreakAgent:
    """OpenClaw LLM 기반 줄바꿈 에이전트"""

    def __init__(self, max_length: int = 15):
        """
        Args:
            max_length: 최대 길이 (기본 15자)
        """
        self.max_length = max_length

    def process(self, text: str) -> str:
        """
        텍스트를 의미 단위로 줄바꿈

        Args:
            text: 입력 텍스트

        Returns:
            줄바꿈된 텍스트
        """
        # OpenClaw LLM 호출 (sessions_spawn 방식)
        result = self._call_openclaw_llm(text)

        # 결과 파싱
        lines = self._parse_result(result, text)

        return '\n'.join(lines)

    def _call_openclaw_llm(self, text: str) -> str:
        """
        OpenClaw LLM 호출 (sessions_spawn 방식)

        실제로는 OpenClaw의 sessions_spawn API를 사용해야 함.
        여기서는 시뮬레이션.

        Args:
            text: 입력 텍스트

        Returns:
            LLM 응답
        """
        # 프롬프트
        prompt = f"""다음 텍스트를 쇼츠 자막용으로 의미 단위로 줄바꿈해주세요.

규칙:
1. 한 줄당 10-15자
2. 의미 단위로 끊기 (주어+서술어 완결)
3. 단어 중간에 끊지 말 것
4. 조사 뒤에서 자연스럽게 끊기
5. 문장이 끝나면 빈 줄 추가

텍스트:
{text}

줄바꿈 결과만 출력해주세요 (번호 없이):"""

        # 실제 구현에서는 OpenClaw API 호출
        # 예: requests.post("http://localhost:18789/api/sessions_spawn", ...)

        # 시뮬레이션 (실제로는 LLM 응답)
        # 이 부분은 OpenClaw가 실행될 때 자동으로 처리됨
        return self._simulate_llm_response(text)

    def _simulate_llm_response(self, text: str) -> str:
        """
        LLM 응답 시뮬레이션 (실제로는 LLM API 호출)

        Args:
            text: 입력 텍스트

        Returns:
            시뮬레이션 결과
        """
        # 이 부분은 OpenClaw가 실행될 때 실제 LLM으로 대체됨
        # 지금은 기본 로직 사용
        sentences = re.split(r'([.!?。!?])', text)
        sentences = [''.join(i) for i in zip(sentences[0::2], sentences[1::2] + [''])]
        sentences = [s.strip() for s in sentences if s.strip()]

        result = []
        for sentence in sentences:
            if len(sentence) <= self.max_length:
                result.append(sentence)
            else:
                # 공백 기준 분할 (시뮬레이션)
                words = sentence.split()
                current = ""

                for word in words:
                    test = current + (" " if current else "") + word

                    if len(test) <= self.max_length:
                        current = test
                    else:
                        if current:
                            result.append(current)
                        current = word

                if current:
                    result.append(current)

            result.append("")

        if result and result[-1] == "":
            result.pop()

        return '\n'.join(result)

    def _parse_result(self, result: str, original: str) -> List[str]:
        """
        LLM 결과 파싱

        Args:
            result: LLM 응답
            original: 원본 텍스트

        Returns:
            분할된 라인 리스트
        """
        lines = [l.strip() for l in result.split('\n') if l.strip()]
        return lines

    def get_timing(self, text: str) -> List[Tuple[str, float]]:
        """자막 타이밍 계산"""
        lines = [l for l in self.process(text).split('\n') if l.strip()]
        timing = []

        for line in lines:
            korean_chars = len([c for c in line if '가' <= c <= '힣'])
            spaces = line.count(' ')

            time = korean_chars * 0.15 + spaces * 0.05
            time = max(1.0, min(2.5, time))

            timing.append((line, time))

        return timing


def process_shorts_script(text: str, max_length: int = 15) -> str:
    """쇼츠 대본 줄바꿈 처리 (편의 함수)"""
    agent = LineBreakAgent(max_length)
    return agent.process(text)


if __name__ == "__main__":
    # 테스트
    text = "하이닉스가 미친 듯이 날뛰고 있습니다. 이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데, HBM은 AI 돌릴 때 반드시 필요한 메모리라고만 알고 계시면 됩니다."

    agent = LineBreakAgent(max_length=15)

    print("=== OpenClaw GLM-4.7-Flash 기반 의미 단위 줄바꿈 ===")
    print()
    result = agent.process(text)
    print(result)
    print()

    timing = agent.get_timing(text)
    for i, (subtitle, time) in enumerate(timing, 1):
        print(f"{i:03d}|{subtitle} ({time:.1f}초)")

    print(f"\n총 {len(timing)}개, {sum(t for _, t in timing):.1f}초")
    print("\n⚠️ 실제 사용 시 OpenClaw API 연동 필요")
