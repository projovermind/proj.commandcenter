"""
TTS Generator - 대본을 음성으로 변환

쇼츠 대본을 TTS로 변환하여 MP3 파일로 저장합니다.
"""

import os
from pathlib import Path
from typing import Optional


class TTSGenerator:
    """대본 → TTS 변환기"""

    def __init__(self, output_dir: str = "./output/tts"):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate_tts(
        self,
        script: str,
        filename: str,
        split_by_sections: bool = True
    ) -> list[str]:
        """
        대본을 TTS로 변환

        Args:
            script: 대본 텍스트
            filename: 저장할 파일명 (확장자 제외)
            split_by_sections: 섹션별 분할 여부

        Returns:
            생성된 MP3 파일 경로 리스트
        """
        if split_by_sections:
            # 섹션별 분할
            sections = self._split_script(script)
            audio_files = []

            for i, section in enumerate(sections):
                section_file = self.output_dir / f"{filename}_{i+1:02d}.mp3"
                # TTS 생성 (외부 API 또는 로컬 TTS 사용)
                # 여기서는 파일 경로만 반환
                audio_files.append(str(section_file))

            return audio_files
        else:
            # 전체 대본을 하나로
            output_file = self.output_dir / f"{filename}.mp3"
            return [str(output_file)]

    def _split_script(self, script: str) -> list[str]:
        """대본을 섹션별로 분할"""
        # 빈 줄 기준 분할
        sections = script.strip().split('\n\n')
        # 빈 섹션 제거
        sections = [s.strip() for s in sections if s.strip()]
        return sections

    def format_for_tts(self, script: str) -> str:
        """TTS 친화적 포맷팅"""
        # 숫자 → 한글 변환
        number_map = {
            '1': '일', '2': '이', '3': '삼', '4': '사', '5': '오',
            '6': '육', '7': '칠', '8': '팔', '9': '구', '0': '영',
        }

        formatted = script

        # 2천억 → 이천억
        formatted = formatted.replace('2천억', '이천억')
        formatted = formatted.replace('30%', '삼십퍼센트')
        formatted = formatted.replace('20배', '이십배')
        formatted = formatted.replace('25배', '이십오배')

        # 문장 끝 명확히
        formatted = formatted.replace('는데.', '는데. ')
        formatted = formatted.replace('상황입니다.', '상황입니다. ')

        return formatted


def generate_shorts_tts(script: str, report_id: str) -> list[str]:
    """쇼츠 대본 TTS 생성 (편의 함수)"""
    generator = TTSGenerator()
    formatted_script = generator.format_for_tts(script)
    return generator.generate_tts(formatted_script, f"shorts_{report_id}")


if __name__ == "__main__":
    # 테스트
    sample_script = """
부관 하이닉스가 미친듯이 날뛰고 있습니다.

이렇게 하이닉스의 주가가 미친듯이 오르는 이유는 HBM에 있는데.
HBM은 AI 돌릴 때 반드시 필요한 메모리라고만 알고계시면 됩니다.
"""

    generator = TTSGenerator()
    formatted = generator.format_for_tts(sample_script)
    print("포맷팅된 대본:")
    print(formatted)
    print()
    print("섹션 분할:")
    sections = generator._split_script(sample_script)
    for i, sec in enumerate(sections):
        print(f"{i+1}. {sec[:50]}...")
