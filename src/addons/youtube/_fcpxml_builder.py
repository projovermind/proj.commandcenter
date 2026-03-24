#!/usr/bin/env python3
"""
FCPXML XML 빌드 Mixin (FCPXMLGenerator용)
XML 요소 생성: 리소스 등록, 비디오 스파인, 오디오/자막 트랙
"""

import os
from pathlib import Path
from typing import Dict
from xml.etree.ElementTree import Element, SubElement


class FCPXMLBuilderMixin:
    """FCPXML XML 구조 빌드 메서드"""

    def _build_fcpxml(self, total_duration: float) -> Element:
        """FCPXML 전체 구조 빌드"""

        # Root: <fcpxml version="1.11">
        fcpxml = Element("fcpxml", version="1.11")

        # Resources
        resources = SubElement(fcpxml, "resources")

        # Format resource (비디오 포맷 정의)
        fmt_id = "r0"
        SubElement(resources, "format", {
            "id": fmt_id,
            "name": f"FFVideoFormat{self.height}p{int(self.fps)}",
            "frameDuration": self._to_rational(1.0 / self.fps),
            "width": str(self.width),
            "height": str(self.height),
        })

        # 미디어 리소스 등록
        self._register_resources(resources, fmt_id)

        # Library > Event > Project
        library = SubElement(fcpxml, "library")
        event = SubElement(library, "event", name=self.project_name)
        project = SubElement(event, "project", name=self.project_name)

        # Sequence (메인 타임라인)
        sequence = SubElement(project, "sequence", {
            "format": fmt_id,
            "duration": self._to_rational(total_duration),
            "tcStart": "0s",
            "tcFormat": "NDF",
        })

        spine = SubElement(sequence, "spine")

        # 비디오/사진 트랙 (메인 스파인)
        self._build_video_spine(spine, fmt_id)

        # 오디오 트랙 (연결 클립)
        if self.audio_path:
            self._build_audio_track(spine)

        # 자막 트랙 (타이틀)
        if self.subtitles:
            self._build_subtitle_track(spine)

        return fcpxml

    def _register_resources(self, resources: Element, fmt_id: str):
        """미디어 파일 리소스 등록"""
        # 오디오 리소스
        if self.audio_path and os.path.exists(self.audio_path):
            r_id = self._next_resource_id()
            self._resources["audio_main"] = {"id": r_id, "path": self.audio_path}
            SubElement(resources, "asset", {
                "id": r_id,
                "name": Path(self.audio_path).stem,
                "src": f"file://{os.path.abspath(self.audio_path)}",
                "hasAudio": "1",
                "hasVideo": "0",
                "audioSources": "1",
                "audioChannels": "2",
                "audioRate": "44100",
            })

        # 비디오/사진 리소스
        for seg in self.segments:
            fp = seg.get("file_path")
            if not fp or not os.path.exists(fp):
                continue

            r_id = self._next_resource_id()
            key = f"seg_{seg['index']}"
            self._resources[key] = {"id": r_id, "path": fp}

            if seg["media_type"] == "ai_video":
                SubElement(resources, "asset", {
                    "id": r_id,
                    "name": Path(fp).stem,
                    "src": f"file://{os.path.abspath(fp)}",
                    "hasAudio": "0",
                    "hasVideo": "1",
                    "format": fmt_id,
                    "duration": self._to_rational(seg["duration"]),
                })
            elif seg["media_type"] == "stock_photo":
                SubElement(resources, "asset", {
                    "id": r_id,
                    "name": Path(fp).stem,
                    "src": f"file://{os.path.abspath(fp)}",
                    "hasAudio": "0",
                    "hasVideo": "1",
                    "format": fmt_id,
                })

    def _build_video_spine(self, spine: Element, fmt_id: str):
        """메인 비디오 스파인 빌드"""
        offset = 0.0

        for seg in self.segments:
            dur = seg["duration"]
            key = f"seg_{seg['index']}"
            res = self._resources.get(key)

            if seg["media_type"] == "ai_video" and res:
                # 영상 클립
                clip = SubElement(spine, "asset-clip", {
                    "ref": res["id"],
                    "offset": self._to_rational(offset),
                    "duration": self._to_rational(dur),
                    "name": f"영상_{seg['index']:02d}",
                    "format": fmt_id,
                })

            elif seg["media_type"] == "stock_photo" and res:
                # 사진 클립 (Ken Burns 효과 없이 정지 이미지)
                clip = SubElement(spine, "asset-clip", {
                    "ref": res["id"],
                    "offset": self._to_rational(offset),
                    "duration": self._to_rational(dur),
                    "name": f"사진_{seg['index']:02d}",
                    "format": fmt_id,
                })

            elif seg["media_type"] == "news_article":
                # 뉴스: 검은 배경 + 텍스트 오버레이 (placeholder)
                gap = SubElement(spine, "gap", {
                    "offset": self._to_rational(offset),
                    "duration": self._to_rational(dur),
                    "name": f"기사_{seg['index']:02d}",
                })
                # 텍스트 오버레이 (기사 제목)
                if seg.get("text"):
                    self._add_title(gap, 0.0, dur, seg["text"],
                                    font_size=60, position_y=0)

            else:
                # gap (빈 공간)
                SubElement(spine, "gap", {
                    "offset": self._to_rational(offset),
                    "duration": self._to_rational(dur),
                    "name": f"빈_{seg['index']:02d}",
                })

            offset += dur

    def _build_audio_track(self, spine: Element):
        """오디오 트랙을 스파인의 첫 번째 클립에 연결"""
        res = self._resources.get("audio_main")
        if not res:
            return

        # 스파인의 첫 번째 자식에 오디오를 연결
        first_child = spine[0] if len(spine) > 0 else spine
        audio_clip = SubElement(first_child, "audio", {
            "ref": res["id"],
            "offset": "0s",
            "duration": self._to_rational(self.audio_duration),
            "lane": "-1",
            "role": "dialogue",
        })

    def _build_subtitle_track(self, spine: Element):
        """자막 타이틀 트랙"""
        if not spine or len(spine) == 0:
            return

        # 각 자막을 스파인의 첫 번째 클립에 연결된 타이틀로 추가
        first_child = spine[0] if len(spine) > 0 else spine

        for i, sub in enumerate(self.subtitles):
            self._add_title(
                first_child,
                sub["start"],
                sub["end"] - sub["start"],
                sub["text"],
                font_size=42,
                position_y=-400,  # 하단
                lane=1,
            )

    def _add_title(self, parent: Element, offset: float, duration: float,
                   text: str, font_size: int = 42, position_y: int = -400,
                   lane: int = None):
        """텍스트 타이틀 요소 추가"""
        attrs = {
            "offset": self._to_rational(offset),
            "duration": self._to_rational(duration),
            "name": text[:20],
        }
        if lane is not None:
            attrs["lane"] = str(lane)

        title = SubElement(parent, "title", attrs)

        # 텍스트 스타일
        text_elem = SubElement(title, "text")
        text_style = SubElement(text_elem, "text-style", {
            "font": "AppleSDGothicNeo-Bold",
            "fontSize": str(font_size),
            "fontColor": "1 1 1 1",
            "strokeColor": "0 0 0 1",
            "strokeWidth": "2",
            "alignment": "center",
        })
        text_style.text = text

        # 위치
        SubElement(title, "param", {
            "name": "Position",
            "key": "9999/999166631/999166633/2",
            "value": f"0 {position_y}",
        })
