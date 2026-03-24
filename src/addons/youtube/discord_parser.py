"""
Discord 명령어 파서 — TTS 관련 Discord 명령어 파싱
캐릭터 관리, 프리셋, 음성 설정 파라미터 추출
"""

import re
from typing import Optional, Dict, Any, Tuple

from .tts_models import VoiceSettings, VOICE_PRESETS


class DiscordCommandParser:
    """Discord 명령어 파서"""

    @staticmethod
    def parse_character_command(text: str) -> Tuple[Optional[str], str]:
        """$캐릭터명 [텍스트] 명령어 파싱"""
        match = re.match(r'^\$(\S+)\s*(.*)$', text.strip())
        if match:
            return match.group(1), match.group(2).strip()
        return None, text

    @staticmethod
    def parse_character_add(text: str) -> Tuple[Optional[Dict[str, Any]], str]:
        """$캐릭터추가 명령어 파싱"""
        match = re.match(r'^\$캐릭터추가\s+(.+)$', text.strip())
        if not match:
            return None, "사용법: `$캐릭터추가 {이름} voice_id=xxx [pitch=0] [speed=1.0] [emotion=normal] [description=설명]`"

        params_str = match.group(1).strip()
        parts = params_str.split(None, 1)
        if not parts:
            return None, "캐릭터 이름을 입력해주세요."

        name = parts[0]
        params = {'name': name}

        if len(parts) > 1:
            rest = parts[1]
            for m in re.finditer(r'(\w+)=([^\s]+(?:\s+[^\s=]+)*?)(?=\s+\w+=|$)', rest):
                key = m.group(1).lower()
                value = m.group(2).strip()

                if key == 'voice_id':
                    params['voice_id'] = value
                elif key == 'pitch':
                    try: params['pitch'] = int(value)
                    except ValueError: return None, f"pitch 값은 정수여야 합니다: {value}"
                elif key == 'speed':
                    try: params['speed'] = float(value)
                    except ValueError: return None, f"speed 값은 숫자여야 합니다: {value}"
                elif key == 'tempo':
                    try: params['tempo'] = float(value)
                    except ValueError: return None, f"tempo 값은 숫자여야 합니다: {value}"
                elif key == 'emotion':
                    params['emotion'] = value
                elif key in ('intensity', 'emotion_intensity'):
                    try: params['emotion_intensity'] = float(value)
                    except ValueError: return None, f"intensity 값은 숫자여야 합니다: {value}"
                elif key == 'model':
                    params['model'] = value
                elif key in ('description', 'desc'):
                    params['description'] = value

        if 'voice_id' not in params:
            return None, "❌ voice_id는 필수 파라미터입니다."

        return params, ""

    @staticmethod
    def parse_character_delete(text: str) -> Tuple[Optional[str], str]:
        """$캐릭터삭제 명령어 파싱"""
        match = re.match(r'^\$캐릭터삭제\s+(\S+)$', text.strip())
        if not match:
            return None, "사용법: `$캐릭터삭제 {이름}`"
        return match.group(1), ""

    @staticmethod
    def is_character_management_command(text: str) -> bool:
        """캐릭터 관리 명령어인지 확인"""
        t = text.strip()
        return (t.startswith('$캐릭터추가') or t.startswith('$캐릭터삭제') or
                t.startswith('$캐릭터목록') or t.startswith('$캐릭터정보'))

    @staticmethod
    def parse(text: str) -> Tuple[VoiceSettings, str]:
        """
        Discord 명령어 파싱 — 프리셋, 캐릭터, 피치, 속도, 감정 등 추출
        Returns: (VoiceSettings, 대본_텍스트)
        """
        settings = VoiceSettings()
        script = text.strip()

        # 프리셋
        preset_match = re.search(r'프리셋:\s*(\S+)', text)
        if preset_match:
            preset_name = preset_match.group(1)
            if preset_name in VOICE_PRESETS:
                preset = VOICE_PRESETS[preset_name]
                settings.pitch = preset.pitch
                settings.speed = preset.speed
                settings.tempo = preset.tempo
                settings.emotion = preset.emotion
                settings.emotion_intensity = preset.emotion_intensity
                settings.model = preset.model
                script = re.sub(r'프리셋:\s*\S+\s*', '', script)

        # 캐릭터
        character_match = re.search(r'(?:캐릭터|성우|보이스|voice):\s*(\S+)', text)
        if character_match:
            settings.voice_name = character_match.group(1)
            script = re.sub(r'(?:캐릭터|성우|보이스|voice):\s*\S+\s*', '', script)

        # 모델
        model_match = re.search(r'(?:모델|model):\s*(\S+)', text)
        if model_match:
            model = model_match.group(1)
            if model in ("ssfm-v21", "v21"): settings.model = "ssfm-v21"
            elif model in ("ssfm-v30", "v30"): settings.model = "ssfm-v30"
            script = re.sub(r'(?:모델|model):\s*\S+\s*', '', script)

        # 피치 (-12 ~ 12)
        pitch_match = re.search(r'(?:피치|pitch):\s*(-?\d+)', text)
        if pitch_match:
            settings.pitch = max(-12, min(12, int(pitch_match.group(1))))
            script = re.sub(r'(?:피치|pitch):\s*-?\d+\s*', '', script)

        # 속도 (0.5 ~ 2.0)
        speed_match = re.search(r'(?:속도|스피드|speed):\s*([\d.]+)', text)
        if speed_match:
            settings.speed = max(0.5, min(2.0, float(speed_match.group(1))))
            script = re.sub(r'(?:속도|스피드|speed):\s*[\d.]+\s*', '', script)

        # 템포 (0.5 ~ 2.0)
        tempo_match = re.search(r'(?:템포|tempo):\s*([\d.]+)', text)
        if tempo_match:
            settings.tempo = max(0.5, min(2.0, float(tempo_match.group(1))))
            script = re.sub(r'(?:템포|tempo):\s*[\d.]+\s*', '', script)

        # 볼륨 (0 ~ 200)
        volume_match = re.search(r'(?:볼륨|음량|volume):\s*(\d+)', text)
        if volume_match:
            settings.volume = max(0, min(200, int(volume_match.group(1))))
            script = re.sub(r'(?:볼륨|음량|volume):\s*\d+\s*', '', script)

        # 감정
        emotion_match = re.search(r'(?:감정|톤|emotion):\s*(\S+)', text)
        if emotion_match:
            emotion = emotion_match.group(1).lower()
            emotion_map = {
                '중립': 'normal', '밝은': 'happy', '행복': 'happy',
                '슬픈': 'sad', '우울': 'sad', '화난': 'angry', '분노': 'angry',
                '속삭임': 'whisper', '톤업': 'toneup', '톤다운': 'tonedown'
            }
            settings.emotion = emotion_map.get(emotion, emotion)
            script = re.sub(r'(?:감정|톤|emotion):\s*\S+\s*', '', script)

        # 감정 강도
        intensity_match = re.search(r'(?:강도|intensity):\s*([\d.]+)', text)
        if intensity_match:
            settings.emotion_intensity = max(0.0, min(2.0, float(intensity_match.group(1))))
            script = re.sub(r'(?:강도|intensity):\s*[\d.]+\s*', '', script)

        # 대본 추출
        script_match = re.search(r'[\["\'\]](.+?)[\]"\'\]]', script, re.DOTALL)
        if script_match:
            script = script_match.group(1)
        else:
            script = script.strip()

        return settings, script
