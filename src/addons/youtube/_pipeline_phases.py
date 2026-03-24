#!/usr/bin/env python3
"""
파이프라인 Phase 실행 Mixin (VideoProductionPipeline용)
Phase 1~4: 프롬프트 생성, TTS, 줄바꿈, 미디어 검색, 자막, FCPXML
"""

import os
import re
import json
import asyncio
from typing import Dict, List


class PipelinePhasesMixin:
    """파이프라인 Phase 1~4 개별 작업 메서드"""

    # ================================================================
    # Phase 1 작업들
    # ================================================================

    def _generate_prompts(self, script: str, character_project: str = None,
                          character_name: str = None) -> Dict:
        """프롬프트 생성 (캐릭터 기반 또는 키워드 기반)"""
        result = {"segments": [], "type": None}

        try:
            if character_project and character_name:
                # 캐릭터 기반 프롬프트
                from addons.youtube.character_video_prompt_generator import CharacterVideoPromptGenerator
                gen = CharacterVideoPromptGenerator()
                prompt_text = gen.generate_prompt(character_project, character_name, script)
                result["type"] = "character"
                result["raw_output"] = prompt_text

                # 분절 파싱
                segments = self._parse_character_prompts(prompt_text)
                result["segments"] = segments
            else:
                # 키워드 기반 프롬프트 (+ 미디어 분류)
                from addons.youtube.video_prompt_generator import VideoPromptGenerator
                gen = VideoPromptGenerator()
                prompts = gen.generate_prompts_from_script(
                    script, classify_media=self.classify_media
                )
                result["type"] = "keyword"
                result["segments"] = prompts

            # 프롬프트 파일 저장
            prompt_path = os.path.join(self.output_dir, "prompts.json")
            with open(prompt_path, "w", encoding="utf-8") as f:
                json.dump(result["segments"], f, ensure_ascii=False, indent=2)
            result["file_path"] = prompt_path

            print(f"  프롬프트: {len(result['segments'])}개 분절 생성")

        except Exception as e:
            result["error"] = str(e)
            print(f"  프롬프트 생성 오류: {e}")

        return result

    def _line_break(self, script: str) -> Dict:
        """줄바꿈 처리"""
        result = {"formatted_text": None, "file_path": None}

        try:
            from addons.youtube.line_break import line_break
            formatted = line_break(script)
            result["formatted_text"] = formatted

            # 파일 저장
            lb_path = os.path.join(self.output_dir, "formatted_script.txt")
            with open(lb_path, "w", encoding="utf-8") as f:
                f.write(formatted)
            result["file_path"] = lb_path

            line_count = formatted.count('\n') + 1
            print(f"  줄바꿈: {line_count}줄 생성")

        except Exception as e:
            result["error"] = str(e)
            print(f"  줄바꿈 오류: {e}")

        return result

    def _generate_tts_sync(self, tts_command: str) -> Dict:
        """TTS 생성 (비동기 -> 동기 래핑)"""
        result = {"audio_path": None, "duration": 0.0}

        try:
            from addons.youtube.tts_typecast import generate_tts_from_discord
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                tts_result = loop.run_until_complete(
                    generate_tts_from_discord(tts_command, title=self.project_name)
                )
            finally:
                loop.close()

            if tts_result.success and tts_result.audio_path:
                result["audio_path"] = tts_result.audio_path
                result["duration"] = tts_result.duration
                print(f"  TTS: {tts_result.duration:.1f}초 음성 생성")
            else:
                result["error"] = tts_result.error_message or "TTS 생성 실패"
                print(f"  TTS 실패: {result['error']}")

        except Exception as e:
            result["error"] = str(e)
            print(f"  TTS 오류: {e}")

        return result

    # ================================================================
    # Phase 2: 미디어 소스 검색
    # ================================================================

    def _fetch_media_sources(self, prompt_result: Dict) -> Dict:
        """프롬프트 결과 기반 미디어 소스 검색"""
        result = {"fetched": [], "file_path": None}

        try:
            segments = prompt_result.get("segments", [])
            if not segments:
                return result

            # stock_photo나 news_article이 있는지 확인
            needs_fetch = any(
                s.get("media_type") in ("stock_photo", "news_article")
                for s in segments
            )

            if not needs_fetch:
                print("  모든 분절이 AI 영상 -> 미디어 검색 스킵")
                result["fetched"] = segments
                return result

            from addons.youtube.media_fetcher import MediaFetcher
            fetcher = MediaFetcher(save_dir=os.path.join(self.output_dir, "media"))
            fetched = fetcher.fetch_all(segments)
            result["fetched"] = fetched

            # 요약
            photo_ok = sum(1 for f in fetched
                          if f.get("media_result", {}) and f["media_result"].get("success")
                          and f["media_type"] == "stock_photo")
            news_ok = sum(1 for f in fetched
                         if f.get("media_result", {}) and f["media_result"].get("success")
                         and f["media_type"] == "news_article")
            print(f"  사진: {photo_ok}개 다운로드 | 기사: {news_ok}개 검색")

            # 결과 저장
            result_path = os.path.join(self.output_dir, "media_sources.json")
            # 직렬화 가능한 형태로 변환
            serializable = []
            for f in fetched:
                entry = {k: v for k, v in f.items() if k != "media_result"}
                mr = f.get("media_result")
                if mr:
                    entry["media_result"] = {
                        k: v for k, v in mr.items()
                        if isinstance(v, (str, int, float, bool, type(None)))
                    }
                serializable.append(entry)

            with open(result_path, "w", encoding="utf-8") as fh:
                json.dump(serializable, fh, ensure_ascii=False, indent=2)
            result["file_path"] = result_path

        except Exception as e:
            result["error"] = str(e)
            print(f"  미디어 검색 오류: {e}")

        return result

    # ================================================================
    # Phase 3: 자막
    # ================================================================

    def _generate_subtitles(self, audio_path: str, formatted_script: str) -> Dict:
        """자막 생성"""
        result = {"srt_path": None}

        try:
            from addons.youtube.subtitle_generator import SubtitleGenerator
            gen = SubtitleGenerator()
            srt_path = os.path.join(self.output_dir, "subtitles.srt")
            success = gen.generate_srt(audio_path, formatted_script, srt_path)

            if success:
                result["srt_path"] = srt_path
                print(f"  자막 생성 완료: {srt_path}")
            else:
                result["error"] = "자막 생성 실패"
                print("  자막 생성 실패")

        except Exception as e:
            result["error"] = str(e)
            print(f"  자막 오류: {e}")

        return result

    # ================================================================
    # Phase 4: FCPXML
    # ================================================================

    def _generate_fcpxml(self) -> Dict:
        """FCPXML 프로젝트 파일 생성"""
        result = {"fcpxml_path": None}

        try:
            from addons.youtube.fcpxml_generator import FCPXMLGenerator
            gen = FCPXMLGenerator(project_name=self.project_name)

            # 미디어 소스 수집
            media = self.results.get("media_sources", {})
            segments = media.get("fetched") if media else None

            if not segments:
                # 프롬프트 결과에서 가져옴
                prompts = self.results.get("prompts", {})
                segments = prompts.get("segments", [])

            if not segments:
                result["error"] = "분절 데이터 없음"
                print("  분절 데이터가 없어서 FCPXML 생성 스킵")
                return result

            # 오디오
            tts = self.results.get("tts", {})
            audio_path = tts.get("audio_path") if tts else None

            # 자막
            subs = self.results.get("subtitles", {})
            srt_path = subs.get("srt_path") if subs else None

            # FCPXML 생성
            fcpxml_path = os.path.join(self.output_dir, f"{self.project_name}.fcpxml")
            output = gen.from_pipeline_results(
                segments=segments,
                audio_path=audio_path,
                srt_path=srt_path,
            )
            result["fcpxml_path"] = output
            print(f"  FCPXML 생성: {output}")
            print(f"  {gen.summary()}")

        except Exception as e:
            result["error"] = str(e)
            print(f"  FCPXML 오류: {e}")

        return result

    # ================================================================
    # 유틸리티
    # ================================================================

    def _parse_character_prompts(self, prompt_text: str) -> List[Dict]:
        """캐릭터 프롬프트 생성기 출력 파싱"""
        segments = []
        current = {}

        for line in prompt_text.split('\n'):
            line = line.strip()
            if not line:
                if current:
                    segments.append(current)
                    current = {}
                continue

            match = re.match(r'\[분절\s*(\d+)\]', line)
            if match:
                if current:
                    segments.append(current)
                current = {
                    "index": int(match.group(1)),
                    "media_type": "ai_video",
                }
            elif line.startswith("원문:"):
                current["text"] = line[3:].strip()
            elif line.startswith("프롬프트:"):
                current["prompt"] = line[5:].strip()

        if current:
            segments.append(current)

        return segments
