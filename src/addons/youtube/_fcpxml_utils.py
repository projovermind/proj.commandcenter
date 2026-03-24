#!/usr/bin/env python3
"""
FCPXML 유틸리티 Mixin (FCPXMLGenerator용)
시간 변환, 오디오 길이 추출, SRT 파싱
"""

import os
import re
import json
import subprocess
from math import gcd
from typing import Dict, List


class FCPXMLUtilsMixin:
    """FCPXML 유틸리티 메서드"""

    def _to_rational(self, seconds: float) -> str:
        """초 -> FCPXML 유리수 형식 (예: "300/30s" = 10초)"""
        if seconds == 0:
            return "0s"

        # 정수 프레임 수로 변환
        frames = round(seconds * self.fps)
        fps_int = int(self.fps)

        # 최대공약수로 약분
        g = gcd(frames, fps_int)
        num = frames // g
        den = fps_int // g

        if den == 1:
            return f"{num}s"
        return f"{num}/{den}s"

    def _next_resource_id(self) -> str:
        """다음 리소스 ID"""
        self._resource_counter += 1
        return f"r{self._resource_counter}"

    def _calc_total_duration(self) -> float:
        """타임라인 총 길이"""
        seg_total = sum(s["duration"] for s in self.segments) if self.segments else 0
        return max(seg_total, self.audio_duration)

    def _get_audio_duration(self, path: str) -> float:
        """오디오 파일 길이 추출 (ffprobe 사용)"""
        try:
            result = subprocess.run(
                ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                 "-of", "json", path],
                capture_output=True, text=True, timeout=10
            )
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
        except Exception:
            # ffprobe 없으면 MP3 헤더에서 추정
            return self._estimate_mp3_duration(path)

    def _estimate_mp3_duration(self, path: str) -> float:
        """MP3 파일 크기 기반 대략적 길이 추정 (fallback)"""
        try:
            size = os.path.getsize(path)
            # 평균 128kbps 가정
            return size / (128 * 1024 / 8)
        except Exception:
            return 60.0  # 기본 1분

    @staticmethod
    def _parse_srt(path: str) -> List[Dict]:
        """SRT 파일 파싱"""
        subtitles = []
        try:
            with open(path, "r", encoding="utf-8") as f:
                content = f.read()
        except Exception:
            return []

        # SRT 블록 파싱
        blocks = re.split(r'\n\s*\n', content.strip())
        for block in blocks:
            lines = block.strip().split('\n')
            if len(lines) < 3:
                continue

            # 타임코드 라인
            tc_match = re.match(
                r'(\d{2}):(\d{2}):(\d{2}),(\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2}),(\d{3})',
                lines[1]
            )
            if not tc_match:
                continue

            g = tc_match.groups()
            start = int(g[0]) * 3600 + int(g[1]) * 60 + int(g[2]) + int(g[3]) / 1000
            end = int(g[4]) * 3600 + int(g[5]) * 60 + int(g[6]) + int(g[7]) / 1000
            text = '\n'.join(lines[2:])

            subtitles.append({"start": start, "end": end, "text": text})

        return subtitles
