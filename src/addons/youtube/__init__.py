"""
YouTube Shorts Addon - 유튜브 쇼츠 자동화

기능:
- 스크립트 생성
- 줄바꿈 처리 (25자 기준)
- TTS 생성
- 자막 생성 (Whisper 기반)
"""

from .script_generator import ScriptGenerator
# from .line_break_agent import LineBreakAgent, process_shorts_script
from .tts_generator import TTSGenerator
from .subtitle_generator import SubtitleGenerator, generate_subtitles
from .youtube_pipeline import YouTubeShortsPipeline

__all__ = [
    "ScriptGenerator",
    # "LineBreakAgent",
    # "process_shorts_script",
    "TTSGenerator",
    "SubtitleGenerator",
    "generate_subtitles",
    "YouTubeShortsPipeline",
]

__version__ = "2.0.0"
