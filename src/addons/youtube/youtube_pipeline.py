"""
YouTube Shorts Pipeline - 전체 워크플로우

1. 스크립트 생성 → 2. 줄바꿈 → 3. TTS 생성 → 4. 자막 생성
"""

import os
from pathlib import Path
from typing import Optional, Dict, Any

from .script_generator import ScriptGenerator
from .line_break_agent import LineBreakAgent
from .tts_generator import TTSGenerator
from .subtitle_generator import SubtitleGenerator


class YouTubeShortsPipeline:
    """유튜브 쇼츠 전체 파이프라인"""

    def __init__(
        self,
        max_subtitle_length: int = 25,
        whisper_model: str = "base",
        output_dir: str = "./output"
    ):
        """
        Args:
            max_subtitle_length: 자막 최대 길이 (기본 25자)
            whisper_model: Whisper 모델 크기 (기본 base)
            output_dir: 출력 디렉토리
        """
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # 각 단계별 에이전트
        self.script_gen = ScriptGenerator()
        self.line_break = LineBreakAgent(max_length=max_subtitle_length)
        self.tts_gen = TTSGenerator()
        self.subtitle_gen = SubtitleGenerator(model_size=whisper_model)

    def run(
        self,
        topic: str,
        style: str = "casual",
        generate_audio: bool = True,
        generate_subtitles: bool = True
    ) -> Dict[str, Any]:
        """
        전체 파이프라인 실행

        Args:
            topic: 주제
            style: 스타일 (casual/formal)
            generate_audio: 오디오 생성 여부
            generate_subtitles: 자막 생성 여부

        Returns:
            결과 딕셔너리
        """
        result = {
            "topic": topic,
            "script": None,
            "formatted_script": None,
            "audio_path": None,
            "subtitle_path": None,
            "timing": None
        }

        try:
            # 1단계: 스크립트 생성
            print(f"\n📝 1단계: 스크립트 생성")
            script = self.script_gen.generate(topic, style=style)
            result["script"] = script
            print(f"✅ 스크립트 생성 완료 ({len(script)}자)")

            # 2단계: 줄바꿈 처리
            print(f"\n📄 2단계: 줄바꿈 처리")
            formatted = self.line_break.process(script)
            result["formatted_script"] = formatted
            print(f"✅ 줄바꿈 완료 ({formatted.count(chr(10))+1}줄)")

            # 타이밍 정보
            timing = self.line_break.get_timing(script)
            result["timing"] = timing

            # 파일 저장
            script_path = self.output_dir / "script.txt"
            with open(script_path, 'w', encoding='utf-8') as f:
                f.write(formatted)
            print(f"💾 저장: {script_path}")

            # 3단계: TTS 생성 (옵션)
            if generate_audio:
                print(f"\n🎙️ 3단계: TTS 생성")
                audio_path = self.output_dir / "audio.mp3"

                # TTS 생성 로직 (구현 필요)
                # self.tts_gen.generate(formatted, str(audio_path))
                # result["audio_path"] = str(audio_path)

                print(f"⚠️ TTS 생성은 별도 구현 필요")

            # 4단계: 자막 생성 (옵션)
            if generate_subtitles and result.get("audio_path"):
                print(f"\n🎬 4단계: 자막 생성")
                subtitle_path = self.output_dir / "subtitles.srt"

                success = self.subtitle_gen.generate_srt(
                    result["audio_path"],
                    formatted,
                    str(subtitle_path)
                )

                if success:
                    result["subtitle_path"] = str(subtitle_path)

            print(f"\n✅ 파이프라인 완료!")
            return result

        except Exception as e:
            print(f"\n❌ 오류 발생: {e}")
            return result

    def process_existing_script(
        self,
        script_path: str,
        generate_audio: bool = False,
        generate_subtitles: bool = False
    ) -> Dict[str, Any]:
        """
        기존 스크립트 처리

        Args:
            script_path: 스크립트 파일 경로
            generate_audio: 오디오 생성 여부
            generate_subtitles: 자막 생성 여부

        Returns:
            결과 딕셔너리
        """
        # 스크립트 로딩
        with open(script_path, 'r', encoding='utf-8') as f:
            script = f.read()

        # 파이프라인 실행 (스크립트 생성 단계 스킵)
        result = {
            "script": script,
            "formatted_script": None,
            "audio_path": None,
            "subtitle_path": None,
            "timing": None
        }

        try:
            # 2단계: 줄바꿈 처리
            print(f"\n📄 줄바꿈 처리")
            formatted = self.line_break.process(script)
            result["formatted_script"] = formatted
            print(f"✅ 줄바꿈 완료 ({formatted.count(chr(10))+1}줄)")

            # 타이밍 정보
            timing = self.line_break.get_timing(script)
            result["timing"] = timing

            # 파일 저장
            output_path = self.output_dir / "formatted_script.txt"
            with open(output_path, 'w', encoding='utf-8') as f:
                f.write(formatted)
            print(f"💾 저장: {output_path}")

            print(f"\n✅ 처리 완료!")
            return result

        except Exception as e:
            print(f"\n❌ 오류 발생: {e}")
            return result


# CLI 진입점
if __name__ == "__main__":
    import sys

    if len(sys.argv) < 2:
        print("사용법:")
        print("  python -m addons.youtube.youtube_pipeline '주제'")
        print("  python -m addons.youtube.youtube_pipeline --script script.txt")
        sys.exit(1)

    pipeline = YouTubeShortsPipeline()

    if sys.argv[1] == "--script":
        # 기존 스크립트 처리
        script_path = sys.argv[2]
        result = pipeline.process_existing_script(script_path)
    else:
        # 새 스크립트 생성
        topic = " ".join(sys.argv[1:])
        result = pipeline.run(topic)

    print(f"\n📊 결과:")
    print(f"  스크립트: {result.get('script', 'N/A')[:50]}...")
    print(f"  줄 수: {result.get('formatted_script', '').count(chr(10))+1}")
    if result.get('timing'):
        print(f"  총 시간: {sum(t for _, t in result['timing']):.1f}초")
