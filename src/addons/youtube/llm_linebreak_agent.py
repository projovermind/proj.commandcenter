"""
Line Break Agent - LLM 기반 의미 단위 줄바꿈

GLM-4.7-Flash를 사용한 정확한 의미 단위 분할
"""

import re
import sys
from pathlib import Path
from typing import List, Tuple, Optional

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401
from utils.llm_client import call_llm, LLMModel


class LineBreakAgent:
    """LLM 기반 줄바꿈 에이전트"""

    def __init__(
        self,
        max_length: int = 15,
        api_key: Optional[str] = None,
        model: str = None
    ):
        """
        Args:
            max_length: 최대 길이 (기본 15자)
            api_key: 무시됨 (호환성 유지)
            model: LLM 모델명
        """
        self.max_length = max_length
        self.model = model or LLMModel.FAST

    def process(self, text: str) -> str:
        """
        텍스트를 의미 단위로 줄바꿈

        Args:
            text: 입력 텍스트

        Returns:
            줄바꿈된 텍스트
        """
        # LLM 프롬프트 생성
        prompt = self._create_prompt(text)

        # LLM 호출
        result = self._call_llm(prompt)

        # 결과 파싱
        lines = self._parse_result(result, text)

        return '\n'.join(lines)

    def _create_prompt(self, text: str) -> str:
        """
        LLM 프롬프트 생성

        Args:
            text: 입력 텍스트

        Returns:
            프롬프트
        """
        return f"""다음 텍스트를 쇼츠 자막용으로 의미 단위로 줄바꿈해주세요.

규칙:
1. 한 줄당 10-15자
2. 의미 단위로 끊기 (주어+서술어 완결)
3. 단어 중간에 끊지 말 것
4. 조사 뒤에서 자연스럽게 끊기
5. 빈 줄로 문단 구분

텍스트:
{text}

줄바꿈 결과만 출력해주세요:"""

    def _call_llm(self, prompt: str) -> str:
        """
        LLM 호출

        Args:
            prompt: 프롬프트

        Returns:
            LLM 응답
        """
        try:
            result = call_llm(
                user_prompt=prompt,
                model=self.model,
                max_tokens=2000
            )
            return result if result else self._fallback_process(prompt)
        except Exception as e:
            print(f"LLM 호출 실패: {e}")
            return self._fallback_process(prompt)

    def _fallback_process(self, text: str) -> str:
        """API 실패 시 기본 로직"""
        sentences = re.split(r'([.!?。!?])', text)
        sentences = [''.join(i) for i in zip(sentences[0::2], sentences[1::2] + [''])]
        return '\n\n'.join([s.strip() for s in sentences if s.strip()])

    def _parse_result(self, result: str, original: str) -> List[str]:
        """
        LLM 결과 파싱

        Args:
            result: LLM 응답
            original: 원본 텍스트

        Returns:
            분할된 라인 리스트
        """
        # LLM 결과에서 텍스트만 추출
        lines = [l.strip() for l in result.split('\n') if l.strip()]

        # 문단 구분을 위한 빈 줄 추가
        final_lines = []
        for i, line in enumerate(lines):
            final_lines.append(line)

            # 다음 라인이 있고, 현재 라인이 마침표로 끝나면 빈 줄 추가
            if i + 1 < len(lines) and line.endswith(('.', '!', '?', '。', '！', '？')):
                final_lines.append("")

        return final_lines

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


def process_shorts_script(
    text: str,
    max_length: int = 15,
    api_key: Optional[str] = None
) -> str:
    """쇼츠 대본 줄바꿈 처리 (편의 함수)"""
    agent = LineBreakAgent(max_length, api_key)
    return agent.process(text)


if __name__ == "__main__":
    # 테스트
    text = "하이닉스가 미친 듯이 날뛰고 있습니다. 이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데, HBM은 AI 돌릴 때 반드시 필요한 메모리라고만 알고 계시면 됩니다."

    agent = LineBreakAgent(max_length=15)

    print("=== Claude Haiku 기반 의미 단위 줄바꿈 ===")
    print()
    result = agent.process(text)
    print(result)
    print()

    timing = agent.get_timing(text)
    for i, (subtitle, time) in enumerate(timing, 1):
        print(f"{i:03d}|{subtitle} ({time:.1f}초)")

    print(f"\n총 {len(timing)}개, {sum(t for _, t in timing):.1f}초")
