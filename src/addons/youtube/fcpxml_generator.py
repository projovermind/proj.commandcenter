#!/usr/bin/env python3
"""
FCPXML 프로젝트 파일 생성기
모든 미디어 소스(영상, 사진, 음성, 자막)를 Final Cut Pro 타임라인으로 조립

사용:
    generator = FCPXMLGenerator()
    generator.add_audio("/path/to/tts.mp3")
    generator.add_segment(1, media_type="ai_video", file_path="/path/to/video.mp4", duration=5.0)
    generator.add_segment(2, media_type="stock_photo", file_path="/path/to/photo.jpg", duration=4.0)
    generator.load_subtitles("/path/to/subtitles.srt")
    generator.generate("/output/project.fcpxml")
"""

import os
import sys
from typing import Dict, List, Optional
from pathlib import Path
from xml.etree.ElementTree import ElementTree, indent

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

from addons.youtube._fcpxml_builder import FCPXMLBuilderMixin
from addons.youtube._fcpxml_utils import FCPXMLUtilsMixin


class FCPXMLGenerator(FCPXMLBuilderMixin, FCPXMLUtilsMixin):
    """Final Cut Pro XML 프로젝트 파일 생성기"""

    def __init__(self, project_name: str = "CommandCenter", fps: float = 30.0,
                 width: int = 1920, height: int = 1080):
        self.project_name = project_name
        self.fps = fps
        self.width = width
        self.height = height

        # 타임라인 데이터
        self.segments: List[Dict] = []        # 비디오/사진 클립
        self.audio_path: Optional[str] = None  # TTS 오디오
        self.audio_duration: float = 0.0       # 오디오 길이 (초)
        self.subtitles: List[Dict] = []        # 자막 [{start, end, text}]

        # 리소스 추적
        self._resources: Dict[str, Dict] = {}
        self._resource_counter = 0

    # ================================================================
    # 데이터 입력
    # ================================================================

    def add_segment(self, index: int, media_type: str, file_path: str = None,
                    duration: float = 5.0, text: str = "", news_url: str = None):
        """
        타임라인 분절 추가.
        media_type: "ai_video", "stock_photo", "news_article", "gap"
        """
        self.segments.append({
            "index": index,
            "media_type": media_type,
            "file_path": file_path,
            "duration": duration,
            "text": text,
            "news_url": news_url,
        })

    def add_audio(self, audio_path: str, duration: float = None):
        """TTS 오디오 추가"""
        self.audio_path = audio_path
        if duration:
            self.audio_duration = duration
        else:
            self.audio_duration = self._get_audio_duration(audio_path)

    def load_subtitles(self, srt_path: str):
        """SRT 파일에서 자막 로드"""
        self.subtitles = self._parse_srt(srt_path)

    def add_subtitle(self, start: float, end: float, text: str):
        """수동 자막 추가"""
        self.subtitles.append({"start": start, "end": end, "text": text})

    # ================================================================
    # FCPXML 생성
    # ================================================================

    def generate(self, output_path: str = None) -> str:
        """FCPXML 파일 생성"""
        if not output_path:
            output_path = os.path.join(
                os.path.dirname(__file__), "output",
                f"{self.project_name}.fcpxml"
            )
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        # 타임라인 총 길이 계산
        total_duration = self._calc_total_duration()

        # XML 빌드
        root = self._build_fcpxml(total_duration)

        # 들여쓰기
        indent(root, space="    ")

        # 파일 저장
        xml_str = self._to_xml_string(root)
        with open(output_path, "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n')
            f.write('<!DOCTYPE fcpxml>\n')
            f.write(xml_str)

        return output_path

    def _to_xml_string(self, root) -> str:
        """Element -> 문자열"""
        from xml.etree.ElementTree import tostring
        return tostring(root, encoding="unicode")

    # ================================================================
    # 편의 메서드: 파이프라인 결과에서 자동 생성
    # ================================================================

    def from_pipeline_results(self, segments: List[Dict], audio_path: str = None,
                              srt_path: str = None) -> str:
        """
        파이프라인 결과를 받아서 FCPXML 자동 생성.

        segments: media_fetcher.fetch_all() 또는 video_prompt_generator 결과
            각 항목에 file_path, media_type, duration 필요
        audio_path: TTS 오디오 경로
        srt_path: SRT 자막 경로

        Returns: 생성된 FCPXML 파일 경로
        """
        # 오디오
        if audio_path:
            self.add_audio(audio_path)

        # 자막
        if srt_path:
            self.load_subtitles(srt_path)

        # 분절별 미디어
        # 오디오가 있으면 각 분절의 길이를 오디오 기준으로 균등 분배
        n_segments = len(segments)
        if n_segments == 0:
            return ""

        if self.audio_duration > 0 and n_segments > 0:
            # 자막이 있으면 자막 타이밍 기반으로 분절 길이 결정
            if self.subtitles and len(self.subtitles) >= n_segments:
                for i, seg in enumerate(segments):
                    sub = self.subtitles[i] if i < len(self.subtitles) else None
                    if sub:
                        dur = sub["end"] - sub["start"]
                    else:
                        dur = self.audio_duration / n_segments
                    seg_duration = max(dur, 2.0)  # 최소 2초

                    self.add_segment(
                        index=seg.get("index") or seg.get("segment", i + 1),
                        media_type=seg.get("media_type", "gap"),
                        file_path=seg.get("file_path") or (
                            seg.get("media_result", {}) or {}
                        ).get("file_path"),
                        duration=seg_duration,
                        text=seg.get("text", ""),
                        news_url=seg.get("news_url"),
                    )
            else:
                # 균등 분배
                seg_duration = self.audio_duration / n_segments
                for i, seg in enumerate(segments):
                    self.add_segment(
                        index=seg.get("index") or seg.get("segment", i + 1),
                        media_type=seg.get("media_type", "gap"),
                        file_path=seg.get("file_path") or (
                            seg.get("media_result", {}) or {}
                        ).get("file_path"),
                        duration=seg_duration,
                        text=seg.get("text", ""),
                    )
        else:
            # 오디오 없으면 기본 5초씩
            for i, seg in enumerate(segments):
                self.add_segment(
                    index=seg.get("index") or seg.get("segment", i + 1),
                    media_type=seg.get("media_type", "gap"),
                    file_path=seg.get("file_path") or (
                        seg.get("media_result", {}) or {}
                    ).get("file_path"),
                    duration=seg.get("duration", 5.0),
                    text=seg.get("text", ""),
                )

        return self.generate()

    def summary(self) -> str:
        """프로젝트 요약"""
        lines = [f"**[FCPXML 프로젝트: {self.project_name}]**\n"]
        lines.append(f"해상도: {self.width}x{self.height} @ {self.fps}fps")

        total = self._calc_total_duration()
        lines.append(f"총 길이: {total:.1f}초 ({total/60:.1f}분)")

        if self.audio_path:
            lines.append(f"오디오: {os.path.basename(self.audio_path)} ({self.audio_duration:.1f}초)")

        type_counts = {}
        for seg in self.segments:
            mt = seg["media_type"]
            type_counts[mt] = type_counts.get(mt, 0) + 1

        icons = {"ai_video": "AI", "stock_photo": "Photo", "news_article": "News", "gap": "Gap"}
        labels = {"ai_video": "AI 영상", "stock_photo": "사진", "news_article": "기사", "gap": "빈 클립"}
        parts = [f"{icons.get(k,'?')} {labels.get(k,k)}: {v}개" for k, v in type_counts.items()]
        if parts:
            lines.append("클립: " + " | ".join(parts))

        if self.subtitles:
            lines.append(f"자막: {len(self.subtitles)}개")

        return "\n".join(lines)


if __name__ == "__main__":
    # 테스트: 더미 데이터로 FCPXML 생성
    gen = FCPXMLGenerator(project_name="테스트_프로젝트")

    # 더미 분절 추가
    gen.add_segment(1, "stock_photo", "/tmp/commandcenter_media/photo_01_copper_ore_mineral.jpg", 5.0, "구리 가격 돌파")
    gen.add_segment(2, "ai_video", None, 5.0, "시장 공포")  # 파일 없어도 gap으로 처리
    gen.add_segment(3, "news_article", None, 4.0, "트럼프 관세 발표")
    gen.add_segment(4, "stock_photo", "/tmp/commandcenter_media/photo_04_factory_manufacturin.jpg", 5.0, "공장 증설")

    # 더미 자막
    gen.add_subtitle(0.0, 5.0, "구리 가격이\n1만 달러를 돌파했습니다")
    gen.add_subtitle(5.0, 10.0, "시장은 공포에\n빠졌습니다")
    gen.add_subtitle(10.0, 14.0, "트럼프가 관세를\n발표했습니다")
    gen.add_subtitle(14.0, 19.0, "반도체 공장\n증설이 시작됩니다")

    output = gen.generate("/tmp/commandcenter_media/test_project.fcpxml")
    print(gen.summary())
    print(f"\nFCPXML 생성 완료: {output}")

    # 파일 내용 미리보기
    with open(output, "r") as f:
        content = f.read()
    print(f"\n파일 크기: {len(content)} bytes")
    print("\n--- FCPXML 미리보기 (첫 50줄) ---")
    for i, line in enumerate(content.split('\n')[:50], 1):
        print(f"  {i:3d} | {line}")
