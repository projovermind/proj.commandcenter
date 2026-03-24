"""
Subtitle Generator - 강제 정렬 기반 자막 생성

오디오 + 대본 → .srt 자막 파일

정밀도 우선순위:
  Tier 1: stable-ts (DTW 강제 정렬, ~50ms 정밀도)
  Tier 2: OpenAI Whisper API 단어 타임스탬프 + 시퀀스 정렬 (~100-200ms)
  Tier 3: 글자수 비례 타이밍 분배 (폴백)
"""

import re
import sys
import datetime
from difflib import SequenceMatcher
from pathlib import Path
from typing import Optional

# CommandCenter src 경로
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)


class SubtitleGenerator:
    """강제 정렬 기반 자막 생성기"""

    def __init__(self, model_size: str = "large-v3"):
        """
        Args:
            model_size: Whisper 모델 크기 (stable-ts 사용 시 적용)
                        정밀도 최대화를 위해 기본값 large-v3
        """
        self.model_size = model_size
        self._stable_model = None

    def generate_srt(
        self,
        audio_path: str,
        transcript_text: str,
        output_path: str,
        language: str = "ko"
    ) -> bool:
        """
        오디오와 대본을 강제 정렬하여 .srt 파일 생성

        Args:
            audio_path: 오디오 파일 경로
            transcript_text: 대본 텍스트 (줄바꿈으로 구분)
            output_path: 출력 .srt 파일 경로
            language: 언어 코드

        Returns:
            성공 여부
        """
        lines = [line.strip() for line in transcript_text.split('\n') if line.strip()]
        if not lines:
            print("❌ 대본이 비어있습니다")
            return False

        # Tier 1: stable-ts 강제 정렬
        segments = self._try_stable_ts(audio_path, lines, language)

        # Tier 2: OpenAI API 단어 타임스탬프 + 정렬
        if segments is None:
            segments = self._try_openai_api(audio_path, lines, language)

        # Tier 3: 글자수 비례 분배
        if segments is None:
            print("⚠️ Tier 3 폴백: 글자수 비례 타이밍 분배")
            segments = self._fallback_proportional(audio_path, lines)

        if segments is None:
            print("❌ 모든 방법 실패")
            return False

        self._write_srt(segments, output_path)
        return True

    # ── Tier 1: stable-ts DTW 강제 정렬 ──

    def _try_stable_ts(self, audio_path, lines, language):
        """stable-ts의 align()으로 DTW 기반 강제 정렬 (~50ms 정밀도)"""
        try:
            import stable_whisper
        except ImportError:
            print("ℹ️ stable-ts 미설치, Tier 2로 전환")
            return None

        try:
            # 모델 lazy loading
            if self._stable_model is None:
                print(f"🔄 stable-ts {self.model_size} 모델 로딩 중...")
                self._stable_model = stable_whisper.load_model(self.model_size)

            full_text = '\n'.join(lines)
            print(f"🔄 [Tier 1] stable-ts 강제 정렬 중: {audio_path}")

            # align(): 대본 텍스트를 오디오에 강제 정렬
            result = self._stable_model.align(
                audio_path,
                full_text,
                language=language,
            )

            # result.segments → 각 세그먼트의 단어별 타임스탬프
            words = []
            for seg in result.segments:
                for word in seg.words:
                    words.append({
                        'word': word.word,
                        'start': word.start,
                        'end': word.end,
                    })

            if not words:
                print("⚠️ stable-ts: 단어 추출 실패, Tier 2로 전환")
                return None

            segments = self._align_words_to_lines(words, lines)
            tier = "Tier 1 (stable-ts DTW)"
            print(f"✅ [{tier}] {len(segments)}개 자막 세그먼트 생성")
            return segments

        except Exception as e:
            print(f"⚠️ stable-ts 오류: {e}, Tier 2로 전환")
            return None

    # ── Tier 2: OpenAI Whisper API + 시퀀스 정렬 ──

    def _try_openai_api(self, audio_path, lines, language):
        """OpenAI Whisper API로 단어 타임스탬프 획득 후 정렬 (~100-200ms)"""
        try:
            from openai import OpenAI
            from utils.config import load_secrets
        except ImportError:
            print("ℹ️ openai 미설치, Tier 3으로 전환")
            return None

        try:
            secrets = load_secrets()
            api_key = secrets.get("openai_api_key")
            if not api_key:
                print("⚠️ OpenAI API 키 없음, Tier 3으로 전환")
                return None

            client = OpenAI(api_key=api_key)

            # 대본 힌트 (도메인 용어 인식률 향상)
            hint = '\n'.join(lines)[:200]

            print(f"🔄 [Tier 2] OpenAI Whisper API 호출 중: {audio_path}")
            with open(audio_path, "rb") as f:
                result = client.audio.transcriptions.create(
                    file=f,
                    model="whisper-1",
                    language=language,
                    response_format="verbose_json",
                    timestamp_granularities=["word"],
                    prompt=hint,
                )

            words = []
            for w in (result.words or []):
                words.append({
                    'word': w.word,
                    'start': w.start,
                    'end': w.end,
                })

            if not words:
                print("⚠️ OpenAI API: 단어 타임스탬프 없음, Tier 3으로 전환")
                return None

            segments = self._align_words_to_lines(words, lines)
            print(f"✅ [Tier 2 (OpenAI API)] {len(segments)}개 자막 세그먼트 생성")
            return segments

        except Exception as e:
            print(f"⚠️ OpenAI API 오류: {e}, Tier 3으로 전환")
            return None

    # ── Tier 3: 글자수 비례 분배 ──

    def _fallback_proportional(self, audio_path, lines):
        """오디오 길이를 글자수 비례로 분배"""
        try:
            duration = self._get_audio_duration(audio_path)
            if duration is None or duration <= 0:
                return None
        except Exception:
            return None

        total_chars = sum(len(line) for line in lines)
        if total_chars == 0:
            return None

        segments = []
        current = 0.0
        for line in lines:
            line_duration = (len(line) / total_chars) * duration
            segments.append((current, current + line_duration, line))
            current += line_duration

        return segments

    # ── 핵심 정렬 알고리즘 ──

    def _align_words_to_lines(self, words, lines):
        """
        단어 타임스탬프 스트림을 대본 줄에 정렬

        알고리즘:
        1. 각 대본 줄을 정규화 (공백/구두점 제거)
        2. 단어를 greedy 소비하며 누적 텍스트가 대본 줄과 매칭되는지 확인
        3. 매칭되면 해당 줄의 start/end를 단어 타임스탬프에서 추출
        """
        segments = []
        word_idx = 0

        for line_idx, line in enumerate(lines):
            target = self._normalize(line)
            if not target:
                continue

            # 이 줄에 할당된 단어들의 시작 인덱스
            line_start_word_idx = word_idx
            accumulated = ""
            best_ratio = 0.0
            best_end_idx = word_idx

            while word_idx < len(words):
                word_text = self._normalize(words[word_idx]['word'])
                accumulated += word_text
                word_idx += 1

                # 매칭 품질 계산
                ratio = SequenceMatcher(None, accumulated, target).ratio()

                if ratio >= best_ratio:
                    best_ratio = ratio
                    best_end_idx = word_idx

                # 종료 조건: 누적 텍스트가 타겟을 충분히 커버
                if len(accumulated) >= len(target):
                    # 오버슈트 체크: 다음 줄이 있고, 현재 비율이 떨어지기 시작하면 중단
                    if ratio < best_ratio - 0.1 and line_idx < len(lines) - 1:
                        # 마지막 단어를 되돌림
                        word_idx -= 1
                        best_end_idx = word_idx
                    break

                # 충분히 좋은 매칭 + 길이도 근접
                if ratio >= 0.7 and len(accumulated) >= len(target) * 0.8:
                    break

            # 타임스탬프 추출
            if line_start_word_idx < len(words) and best_end_idx > 0:
                start_time = words[line_start_word_idx]['start']
                end_time = words[min(best_end_idx, len(words)) - 1]['end']
                segments.append((start_time, end_time, line))
            elif segments:
                # 남은 줄에 대한 외삽
                last_end = segments[-1][1]
                est_duration = max(1.0, len(line) * 0.1)
                segments.append((last_end, last_end + est_duration, line))

        # 남은 줄 처리 (단어가 먼저 소진된 경우)
        remaining_lines = lines[len(segments):]
        if remaining_lines and segments:
            last_end = segments[-1][1]
            total_remaining_chars = sum(len(l) for l in remaining_lines)
            avg_speed = 0.1  # 초/글자 추정

            if len(segments) >= 2:
                total_time = segments[-1][1] - segments[0][0]
                total_chars = sum(len(s[2]) for s in segments)
                if total_chars > 0:
                    avg_speed = total_time / total_chars

            for line in remaining_lines:
                duration = max(1.0, len(line) * avg_speed)
                segments.append((last_end, last_end + duration, line))
                last_end += duration

        # 오버랩 방지: 인접 세그먼트 간 겹침 제거
        for i in range(1, len(segments)):
            prev_end = segments[i - 1][1]
            curr_start = segments[i][0]
            if curr_start < prev_end:
                mid = (prev_end + curr_start) / 2
                segments[i - 1] = (segments[i - 1][0], mid, segments[i - 1][2])
                segments[i] = (mid, segments[i][1], segments[i][2])

        return segments

    # ── 유틸리티 ──

    @staticmethod
    def _normalize(text):
        """한국어 텍스트 정규화: 구두점, 공백 제거"""
        text = re.sub(r'[.,!?;:\'\"()\[\]{}<>~…·\-–—/\\@#$%^&*+=|`]', '', text)
        text = re.sub(r'\s+', '', text)
        return text.lower()

    @staticmethod
    def _get_audio_duration(audio_path):
        """오디오 파일 길이 (초) 반환"""
        try:
            import subprocess
            result = subprocess.run(
                ['ffprobe', '-v', 'quiet', '-show_entries',
                 'format=duration', '-of', 'csv=p=0', audio_path],
                capture_output=True, text=True, timeout=10
            )
            return float(result.stdout.strip())
        except Exception:
            return None

    @staticmethod
    def _format_timestamp(seconds: float) -> str:
        """초 → SRT 타임스탬프 (HH:MM:SS,mmm)"""
        td = datetime.timedelta(seconds=seconds)
        total_seconds = int(td.total_seconds())
        hours = total_seconds // 3600
        minutes = (total_seconds % 3600) // 60
        secs = total_seconds % 60
        millis = int((td.total_seconds() % 1) * 1000)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    def _write_srt(self, segments, output_path):
        """세그먼트 리스트 → .srt 파일"""
        with open(output_path, 'w', encoding='utf-8') as f:
            for i, (start, end, text) in enumerate(segments, 1):
                f.write(f"{i}\n")
                f.write(f"{self._format_timestamp(start)} --> {self._format_timestamp(end)}\n")
                f.write(f"{text}\n\n")

        print(f"✅ .srt 파일 생성: {output_path} ({len(segments)}개 자막)")


def generate_subtitles(
    audio_path: str,
    transcript_text: str,
    output_path: str,
    model_size: str = "large-v3"
) -> bool:
    """
    자막 생성 (편의 함수)

    Args:
        audio_path: 오디오 파일 경로
        transcript_text: 대본 텍스트
        output_path: 출력 .srt 파일 경로
        model_size: Whisper 모델 크기 (stable-ts용)

    Returns:
        성공 여부
    """
    generator = SubtitleGenerator(model_size)
    return generator.generate_srt(audio_path, transcript_text, output_path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="강제 정렬 기반 자막 생성기")
    parser.add_argument("audio", nargs="?", help="오디오 파일 경로")
    parser.add_argument("--transcript", "-t", help="대본 파일 경로")
    parser.add_argument("--output", "-o", help="출력 .srt 경로")
    parser.add_argument("--model", "-m", default="large-v3", help="모델 크기 (default: large-v3)")
    parser.add_argument("--language", "-l", default="ko", help="언어 코드 (default: ko)")
    args = parser.parse_args()

    if args.audio and args.transcript:
        with open(args.transcript, 'r', encoding='utf-8') as f:
            text = f.read()
        out = args.output or args.audio.rsplit('.', 1)[0] + '.srt'
        generate_subtitles(args.audio, text, out, args.model)
    else:
        print("=== 강제 정렬 기반 자막 생성기 ===")
        print("\n사용법:")
        print("  python subtitle_generator.py audio.wav -t script.txt [-o output.srt]")
        print("\n정밀도 순위:")
        print("  Tier 1: stable-ts DTW (pip install stable-ts) — ~50ms")
        print("  Tier 2: OpenAI Whisper API — ~100-200ms")
        print("  Tier 3: 글자수 비례 분배 — 폴백")
