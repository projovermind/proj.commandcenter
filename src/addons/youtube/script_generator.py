"""
Script Generator - 리포트를 유튜브 영상 대본으로 변환
+ 키워드 기반 영상 프롬프트 자동 생성

Project Overmind의 테시스 리포트를 유튜브 영상용 대본으로 변환합니다.
"""

import re
import logging
from pathlib import Path
from typing import Optional

# 새로운 프롬프트 생성기 임포트
from addons.youtube.video_prompt_generator import VideoPromptGenerator
from addons.youtube._script_prompts import SCRIPT_GENERATION_SYSTEM
from addons.youtube._script_data import ScriptDataMixin
from addons.youtube._script_report import ScriptReportMixin
from addons.youtube._script_shorts import ScriptShortsMixin
from utils.llm_client import call_llm, LLMModel

log = logging.getLogger(__name__)

# Overmind 프로젝트 루트
_OVERMIND_ROOT = Path("/Volumes/Core/Vault/\U0001f4bb Projects/Project Overmind")


class ScriptGenerator(ScriptDataMixin, ScriptReportMixin, ScriptShortsMixin):
    """리포트 -> 대본 변환기 + 주제/종목 기반 대본 생성"""

    # 하위 호환성: 클래스 속성으로도 접근 가능
    SCRIPT_GENERATION_SYSTEM = SCRIPT_GENERATION_SYSTEM

    def __init__(self, project_root: str = None):
        if project_root is None:
            self.project_root = _OVERMIND_ROOT
        else:
            self.project_root = Path(project_root)
        self.reports_dir = self.project_root / "src" / "db" / "thesis_reports"
        self.templates_dir = Path(__file__).parent / "templates"
        self.samples_dir = self.templates_dir / "samples"

        # 새로운 프롬프트 생성기 초기화
        self.prompt_generator = VideoPromptGenerator()

    def _load_samples(self) -> str:
        """templates/samples/ 디렉토리에서 샘플 대본들을 로드하여 프롬프트용 텍스트로 반환."""
        if not self.samples_dir.exists():
            return ""

        samples = []
        for i, path in enumerate(sorted(self.samples_dir.glob("*.txt")), 1):
            try:
                content = path.read_text(encoding="utf-8").strip()
                # 파일명에서 라벨 추출 (sample_a_defense.txt → defense)
                label = path.stem.split("_", 2)[-1] if "_" in path.stem else path.stem
                samples.append(f"### 샘플 {i} ({label})\n{content}")
            except Exception as e:
                log.warning("샘플 로드 실패 (%s): %s", path.name, e)
        return "\n\n".join(samples)

    def _build_system_prompt(self) -> str:
        """시스템 프롬프트를 동적으로 구성 (규칙 + 샘플 파일 로드)."""
        samples_text = self._load_samples()
        return self.SCRIPT_GENERATION_SYSTEM.format(samples=samples_text)

    # ── 주제+종목 기반 대본 생성 ──────────────────────────────

    def generate_script_from_topic(self, topic: str, stock: str) -> str:
        """
        주제 + 종목으로 대본 생성 (LLM 기반, 오버마인드 데이터 활용)

        Args:
            topic: 주제 (예: "미국과 이란의 전쟁이 길어지면 길어질수록 유리한 기업")
            stock: 종목 티커 또는 이름 (예: "LMT")

        Returns:
            생성된 대본 문자열
        """
        # 종목 실제 데이터 수집
        stock_data = self._collect_stock_data(stock)

        # 거시경제 컨텍스트 수집
        macro_ctx = self._collect_macro_context()

        # 프롬프트 구성
        prompt_parts = [f"주제: {topic}", f"종목: {stock}"]

        if stock_data:
            prompt_parts.append(f"\n{stock_data}")

        if macro_ctx:
            # 매크로 컨텍스트는 500자로 제한 — 과도한 데이터가 서사를 해침
            macro_trimmed = macro_ctx[:500] if len(macro_ctx) > 500 else macro_ctx
            prompt_parts.append(f"\n[거시경제 배경 (참고만)]\n{macro_trimmed}")

        prompt_parts.append(
            "\n## 작성 지시"
            "\n1. 위 데이터에서 서사의 핵심 논거가 되는 수치 2~3개만 골라 쓸 것."
            "\n2. 나머지 수치는 비유로 대체하거나 아예 생략할 것."
            "\n3. 데이터 나열이 아닌, '왜 이 종목인가'를 스토리로 풀어낼 것."
            "\n4. 제공되지 않은 수치를 지어내지 말 것."
            "\n5. 대본은 800~1200자. 1200자를 넘기지 말 것."
        )

        user_prompt = "\n".join(prompt_parts)

        script = call_llm(
            user_prompt=user_prompt,
            system=self._build_system_prompt(),
            model=LLMModel.CREATIVE,
            max_tokens=4096,
        )

        if not script:
            return f"사령관님, {stock} 대본 생성에 실패했습니다. 다시 시도해주세요."

        return script.strip()

    # ── 프롬프트 추가 ──────────────────────────────

    def add_prompts_to_script(self, script: str) -> str:
        """
        대본에 영상 프롬프트 자동 추가

        Args:
            script: 원본 대본

        Returns:
            프롬프트가 추가된 대본 (텍스트 [프롬프트] 형식)
        """
        # 1~2개의 줄바꿈 기준으로 분절
        segments = re.split(r'\n{1,2}', script)

        result = []
        for segment in segments:
            segment = segment.strip()

            # 빈 줄 건너뜀
            if not segment:
                continue

            # 문장이 너무 짧으면 그대로 추가 (10자 미만)
            if len(segment) < 10:
                result.append(segment + '\n')
                continue

            # 프롬프트 생성
            prompt = self.prompt_generator.generate_prompt(segment)

            # [프롬프트] 형식으로 추가
            result.append(f"{segment} [{prompt}]\n")

        return ''.join(result)


# 편의 함수
def convert_report_to_script(report_id: str, content_type: str = "thesis") -> str:
    """리포트를 대본으로 변환 (편의 함수)"""
    generator = ScriptGenerator()
    return generator.convert_report_to_script(report_id, content_type)


def generate_script(topic: str, stock: str) -> str:
    """주제+종목으로 대본 생성 (편의 함수)"""
    generator = ScriptGenerator()
    return generator.generate_script_from_topic(topic, stock)


if __name__ == "__main__":
    # 테스트
    import sys

    report_id = sys.argv[1] if len(sys.argv) > 1 else "26001"

    try:
        script = convert_report_to_script(report_id)
        print(script)
    except FileNotFoundError as e:
        print(f"오류: {e}")
        sys.exit(1)
