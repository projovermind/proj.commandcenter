#!/usr/bin/env python3
"""
영상 제작 통합 파이프라인 (병렬 실행)
대본 입력 -> TTS + 프롬프트 + 줄바꿈 병렬 -> 영상생성 -> 자막 -> FCPXML

Discord 커맨드: !영상제작 [대본 텍스트]

기존 youtube_pipeline.py를 대체하는 것이 아니라, 전체 영상 제작을 위한 상위 오케스트레이터.
"""

import os
import sys
import time
from pathlib import Path
from typing import Dict, List, Any
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401

from addons.youtube._pipeline_phases import PipelinePhasesMixin
from addons.youtube._pipeline_discord import handle_video_production_command  # noqa: F401


class VideoProductionPipeline(PipelinePhasesMixin):
    """영상 제작 통합 파이프라인 (병렬 실행 지원)"""

    def __init__(self, project_name: str = None, output_dir: str = None,
                 classify_media: bool = True, auto_mode: bool = False):
        """
        Args:
            project_name: 프로젝트명 (FCPXML에 사용)
            output_dir: 출력 디렉토리
            classify_media: 미디어 소스 분류 사용 여부 (사진/기사/영상 구분)
            auto_mode: 프롬프트 확인 없이 자동 진행
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.project_name = project_name or f"video_{timestamp}"
        self.output_dir = output_dir or os.path.join(
            os.path.dirname(__file__), "output", self.project_name
        )
        os.makedirs(self.output_dir, exist_ok=True)

        self.classify_media = classify_media
        self.auto_mode = auto_mode

        # 결과 저장소
        self.results: Dict[str, Any] = {
            "project_name": self.project_name,
            "status": "initialized",
            "script": None,
            "tts": None,
            "line_break": None,
            "prompts": None,
            "media_sources": None,
            "videos": None,
            "subtitles": None,
            "fcpxml": None,
            "errors": [],
            "timing": {},
        }

    # ================================================================
    # 메인 파이프라인
    # ================================================================

    def run(self, script: str, character_project: str = None,
            character_name: str = None, tts_command: str = None) -> Dict:
        """
        전체 파이프라인 실행.

        Args:
            script: 완성된 대본 텍스트
            character_project: 캐릭터 프로젝트명 (없으면 키워드 기반 프롬프트)
            character_name: 캐릭터명
            tts_command: TTS 명령어 (예: "$수빈 [대본]")

        Returns:
            전체 결과 딕셔너리
        """
        self.results["script"] = script
        self.results["status"] = "running"
        total_start = time.time()

        # 대본 저장
        script_path = os.path.join(self.output_dir, "script.txt")
        with open(script_path, "w", encoding="utf-8") as f:
            f.write(script)

        # ==============================
        # Phase 1: 병렬 실행 (TTS + 프롬프트 + 줄바꿈)
        # ==============================
        print("=" * 50)
        print("Phase 1: 병렬 작업 (TTS + 프롬프트 + 줄바꿈)")
        print("=" * 50)

        phase1_start = time.time()
        with ThreadPoolExecutor(max_workers=3) as executor:
            futures = {}

            # 1) 프롬프트 생성 (+ 미디어 분류)
            futures["prompts"] = executor.submit(
                self._generate_prompts, script, character_project, character_name
            )

            # 2) 줄바꿈
            futures["line_break"] = executor.submit(
                self._line_break, script
            )

            # 3) TTS (비동기이므로 래핑)
            if tts_command:
                futures["tts"] = executor.submit(
                    self._generate_tts_sync, tts_command
                )

            # 결과 수집
            for name, future in futures.items():
                try:
                    result = future.result(timeout=120)
                    self.results[name] = result
                    status = "OK" if result else "WARN"
                    print(f"  {status} {name} 완료")
                except Exception as e:
                    self.results["errors"].append(f"{name}: {str(e)}")
                    print(f"  FAIL {name} 실패: {e}")

        phase1_time = time.time() - phase1_start
        self.results["timing"]["phase1_parallel"] = phase1_time
        print(f"\nPhase 1 완료: {phase1_time:.1f}초")

        # ==============================
        # Phase 2: 미디어 소스 검색 (사진/기사)
        # ==============================
        if self.classify_media and self.results.get("prompts"):
            print("\n" + "=" * 50)
            print("Phase 2: 미디어 소스 검색")
            print("=" * 50)

            phase2_start = time.time()
            self.results["media_sources"] = self._fetch_media_sources(
                self.results["prompts"]
            )
            phase2_time = time.time() - phase2_start
            self.results["timing"]["phase2_media"] = phase2_time
            print(f"Phase 2 완료: {phase2_time:.1f}초")

        # ==============================
        # Phase 3: 자막 생성 (TTS + 줄바꿈 결과 필요)
        # ==============================
        tts_result = self.results.get("tts")
        lb_result = self.results.get("line_break")

        if tts_result and lb_result:
            audio_path = tts_result.get("audio_path")
            formatted_script = lb_result.get("formatted_text")

            if audio_path and formatted_script:
                print("\n" + "=" * 50)
                print("Phase 3: 자막 생성")
                print("=" * 50)

                phase3_start = time.time()
                self.results["subtitles"] = self._generate_subtitles(
                    audio_path, formatted_script
                )
                phase3_time = time.time() - phase3_start
                self.results["timing"]["phase3_subtitles"] = phase3_time
                print(f"Phase 3 완료: {phase3_time:.1f}초")

        # ==============================
        # Phase 4: FCPXML 프로젝트 파일 생성
        # ==============================
        print("\n" + "=" * 50)
        print("Phase 4: FCPXML 프로젝트 파일 생성")
        print("=" * 50)

        phase4_start = time.time()
        self.results["fcpxml"] = self._generate_fcpxml()
        phase4_time = time.time() - phase4_start
        self.results["timing"]["phase4_fcpxml"] = phase4_time
        print(f"Phase 4 완료: {phase4_time:.1f}초")

        # ==============================
        # 완료
        # ==============================
        total_time = time.time() - total_start
        self.results["timing"]["total"] = total_time
        self.results["status"] = "completed"

        print("\n" + "=" * 50)
        print(f"전체 파이프라인 완료: {total_time:.1f}초")
        print("=" * 50)

        return self.results

    # ================================================================
    # 결과 요약
    # ================================================================

    def get_summary(self) -> str:
        """파이프라인 결과 요약"""
        r = self.results
        lines = [f"**[영상 제작 결과: {r['project_name']}]**\n"]
        lines.append(f"상태: {r['status']}")

        # 타이밍
        timing = r.get("timing", {})
        if timing.get("total"):
            lines.append(f"총 소요: {timing['total']:.1f}초")
            if timing.get("phase1_parallel"):
                lines.append(f"  Phase 1 (병렬): {timing['phase1_parallel']:.1f}초")
            if timing.get("phase2_media"):
                lines.append(f"  Phase 2 (미디어): {timing['phase2_media']:.1f}초")
            if timing.get("phase3_subtitles"):
                lines.append(f"  Phase 3 (자막): {timing['phase3_subtitles']:.1f}초")
            if timing.get("phase4_fcpxml"):
                lines.append(f"  Phase 4 (FCPXML): {timing['phase4_fcpxml']:.1f}초")

        # 프롬프트
        prompts = r.get("prompts", {})
        if prompts and prompts.get("segments"):
            n = len(prompts["segments"])
            lines.append(f"\n프롬프트: {n}개 분절 ({prompts.get('type', 'unknown')} 모드)")

        # TTS
        tts = r.get("tts", {})
        if tts and tts.get("audio_path"):
            lines.append(f"TTS: {os.path.basename(tts['audio_path'])} ({tts.get('duration',0):.1f}초)")

        # 줄바꿈
        lb = r.get("line_break", {})
        if lb and lb.get("formatted_text"):
            line_count = lb["formatted_text"].count('\n') + 1
            lines.append(f"줄바꿈: {line_count}줄")

        # 미디어 소스
        media = r.get("media_sources", {})
        if media and media.get("fetched"):
            fetched = media["fetched"]
            types = {}
            for f in fetched:
                mt = f.get("media_type", "unknown")
                types[mt] = types.get(mt, 0) + 1
            parts = [f"{k}:{v}" for k, v in types.items()]
            lines.append(f"미디어: {' '.join(parts)}")

        # FCPXML
        fcpxml = r.get("fcpxml", {})
        if fcpxml and fcpxml.get("fcpxml_path"):
            lines.append(f"\nFCPXML: {fcpxml['fcpxml_path']}")

        # 에러
        if r.get("errors"):
            lines.append(f"\n에러 {len(r['errors'])}건:")
            for err in r["errors"]:
                lines.append(f"  - {err}")

        # 출력 디렉토리
        lines.append(f"\n출력: {self.output_dir}")

        return "\n".join(lines)

    def get_output_files(self) -> List[str]:
        """생성된 파일 목록"""
        files = []
        for root, dirs, filenames in os.walk(self.output_dir):
            for fn in filenames:
                files.append(os.path.join(root, fn))
        return sorted(files)


if __name__ == "__main__":
    # 테스트 (LLM/TTS 없이)
    pipeline = VideoProductionPipeline(
        project_name="테스트_구리분석",
        classify_media=True,
    )

    test_script = """구리 가격이 톤당 1만 달러를 돌파했습니다.

시장은 공포에 빠졌고, 원자재 관련주가 일제히 급락했습니다.

트럼프 대통령이 중국산 구리에 25% 관세를 부과한다고 발표했습니다.

반도체 공장 증설이 본격화되고 있습니다."""

    results = pipeline.run(test_script)
    print("\n" + pipeline.get_summary())

    print("\n생성된 파일:")
    for f in pipeline.get_output_files():
        size = os.path.getsize(f) / 1024
        print(f"  {os.path.relpath(f, pipeline.output_dir)} ({size:.0f}KB)")
