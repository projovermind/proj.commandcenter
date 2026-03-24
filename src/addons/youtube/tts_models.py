"""
TTS 데이터 모델 — TTSResult, VoiceSettings, CustomCharacterSettings
프리셋 + 기본 캐릭터 정의 포함
"""

from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field

from typecast.models.tts import TTSModel


@dataclass
class TTSResult:
    """TTS 생성 결과"""
    success: bool
    audio_data: Optional[bytes] = None
    audio_url: Optional[str] = None
    audio_path: Optional[str] = None
    duration: float = 0.0
    format: str = "mp3"
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class VoiceSettings:
    """음성 설정"""
    voice_id: Optional[str] = None
    voice_name: Optional[str] = None
    pitch: int = 0  # -12 ~ 12
    speed: float = 1.0  # 0.5 ~ 2.0 (tempo)
    tempo: float = 1.0  # 0.5 ~ 2.0
    volume: int = 100  # 0 ~ 200
    emotion: str = "normal"  # normal, happy, sad, angry, whisper, toneup, tonedown
    emotion_intensity: float = 1.0  # 0.0 ~ 2.0
    model: str = "ssfm-v30"  # ssfm-v21 or ssfm-v30

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            'voice_id': self.voice_id,
            'voice_name': self.voice_name,
            'pitch': self.pitch,
            'speed': self.speed,
            'tempo': self.tempo,
            'volume': self.volume,
            'emotion': self.emotion,
            'emotion_intensity': self.emotion_intensity,
            'model': self.model
        }

    def get_model(self) -> TTSModel:
        """TTSModel enum 반환"""
        if self.model == "ssfm-v21":
            return TTSModel.SSFM_V21
        return TTSModel.SSFM_V30

    def get_emotion_preset(self) -> Optional[str]:
        """감정 프리셋 반환"""
        emotion_map = {
            "normal": "normal", "neutral": "normal",
            "happy": "happy", "sad": "sad", "angry": "angry",
            "whisper": "whisper", "toneup": "toneup", "tonedown": "tonedown",
            "중립": "normal", "밝은": "happy", "행복": "happy",
            "슬픈": "sad", "우울": "sad", "화난": "angry", "분노": "angry",
        }
        return emotion_map.get(self.emotion.lower(), "normal")


@dataclass
class CustomCharacterSettings:
    """커스텀 캐릭터 설정"""
    voice_id: str
    pitch: int = 0
    speed: float = 1.0
    tempo: float = 1.0
    emotion: str = "normal"
    emotion_intensity: float = 1.0
    model: str = "ssfm-v30"
    description: str = ""

    @classmethod
    def from_dict(cls, name: str, data: Dict[str, Any]) -> 'CustomCharacterSettings':
        """딕셔너리에서 생성"""
        return cls(
            voice_id=data.get('voice_id', ''),
            pitch=data.get('pitch', 0),
            speed=data.get('speed', 1.0),
            tempo=data.get('tempo', 1.0),
            emotion=data.get('emotion', 'normal'),
            emotion_intensity=data.get('emotion_intensity', 1.0),
            model=data.get('model', 'ssfm-v30'),
            description=data.get('description', '')
        )

    def to_dict(self) -> Dict[str, Any]:
        """딕셔너리로 변환"""
        return {
            'voice_id': self.voice_id,
            'pitch': self.pitch,
            'speed': self.speed,
            'tempo': self.tempo,
            'emotion': self.emotion,
            'emotion_intensity': self.emotion_intensity,
            'model': self.model,
            'description': self.description
        }

    def to_voice_settings(self) -> VoiceSettings:
        """VoiceSettings로 변환"""
        return VoiceSettings(
            voice_id=self.voice_id,
            pitch=self.pitch,
            speed=self.speed,
            tempo=self.tempo,
            emotion=self.emotion,
            emotion_intensity=self.emotion_intensity,
            model=self.model
        )


# ── 프리셋 ──

VOICE_PRESETS = {
    "뉴스앵커": VoiceSettings(pitch=2, speed=1.1, tempo=1.0, emotion="normal", model="ssfm-v30"),
    "친근한": VoiceSettings(pitch=1, speed=0.95, tempo=0.95, emotion="happy", emotion_intensity=1.2, model="ssfm-v30"),
    "차분한": VoiceSettings(pitch=-1, speed=0.9, tempo=0.9, emotion="tonedown", model="ssfm-v30"),
    "흥미진진": VoiceSettings(pitch=2, speed=1.2, tempo=1.1, emotion="happy", emotion_intensity=1.5, model="ssfm-v30"),
    "감성적": VoiceSettings(pitch=-2, speed=0.85, tempo=0.85, emotion="sad", emotion_intensity=1.3, model="ssfm-v30"),
    "긴급속보": VoiceSettings(pitch=3, speed=1.3, tempo=1.2, emotion="toneup", emotion_intensity=1.5, model="ssfm-v30"),
    "기본": VoiceSettings(pitch=0, speed=1.0, tempo=1.0, emotion="normal", model="ssfm-v30"),
}

# ── 기본 캐릭터 ──

DEFAULT_CHARACTERS = {
    "준수": "남성, 20대, 밝고 명랑한",
    "민준": "남성, 30대, 차분하고 신뢰감 있는",
    "동현": "남성, 40대, 낮고 안정적인",
    "수빈": "여성, 20대, 밝고 활발한",
    "예린": "여성, 30대, 부드럽고 친절한",
    "지현": "여성, 40대, 차분하고 단정한",
    "나레이터": "중성, 나레이션 전용",
    "AI": "로봇/컴퓨터 느낌"
}
