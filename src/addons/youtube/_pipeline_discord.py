#!/usr/bin/env python3
"""
Discord 통합 커맨드 핸들러 (VideoProductionPipeline용)
!영상제작 커맨드 파싱 및 실행
"""

import re


def handle_video_production_command(text: str) -> str:
    """
    Discord !영상제작 커맨드 핸들러.

    사용법:
        !영상제작 [대본 텍스트]
        !영상제작 --캐릭터 @프로젝트 @캐릭터 [대본]
        !영상제작 --tts "$수빈" [대본]
        !영상제작 --이름 "구리 분석" [대본]

    Returns:
        Discord 응답 메시지 (파일 경로 포함)
    """
    from addons.youtube.video_production_pipeline import VideoProductionPipeline

    text = text.strip()

    # 옵션 파싱
    project_name = None
    character_project = None
    character_name = None
    tts_command = None

    # --이름 "프로젝트명"
    name_match = re.search(r'--이름\s+"([^"]+)"', text)
    if name_match:
        project_name = name_match.group(1)
        text = text[:name_match.start()] + text[name_match.end():]

    # --캐릭터 @프로젝트 @캐릭터
    char_match = re.search(r'--캐릭터\s+@?(\S+)\s+@?(\S+)', text)
    if char_match:
        character_project = char_match.group(1)
        character_name = char_match.group(2)
        text = text[:char_match.start()] + text[char_match.end():]

    # --tts "$캐릭터명"
    tts_match = re.search(r'--tts\s+"([^"]+)"', text)
    if tts_match:
        tts_command = tts_match.group(1)
        text = text[:tts_match.start()] + text[tts_match.end():]

    # 남은 텍스트 = 대본
    script = text.strip()
    if not script:
        return "대본 텍스트를 입력해주세요.\n사용법: `!영상제작 [대본 텍스트]`"

    # TTS 커맨드에 대본 삽입
    if tts_command and "[대본]" not in tts_command:
        tts_command = f"{tts_command} {script}"

    # 파이프라인 실행
    pipeline = VideoProductionPipeline(
        project_name=project_name,
        classify_media=True,
        auto_mode=True,
    )

    try:
        results = pipeline.run(
            script=script,
            character_project=character_project,
            character_name=character_name,
            tts_command=tts_command,
        )
    except Exception as e:
        return f"파이프라인 실행 실패: {e}"

    # 응답 생성
    summary = pipeline.get_summary()

    # 파일 첨부
    fcpxml = results.get("fcpxml", {})
    fcpxml_path = fcpxml.get("fcpxml_path") if fcpxml else None
    if fcpxml_path:
        summary += f"\n\n[[FILE:{fcpxml_path}]]"

    return summary
