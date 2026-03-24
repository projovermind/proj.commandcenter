"""
TTS 봇 - Typecast API 연동 (공식 SDK 사용)
Discord/YouTube 대본을 고품질 한국어 TTS로 변환

Features:
- Typecast 공식 Python SDK 사용 (typecast-python)
- 다양한 캐릭터(성우) 지원
- 피치, 속도, 감정 조절
- 프리셋 지원 (뉴스 앵커, 친근한, 차분한)
- Discord 친화적 명령어 파싱
- 비동기 처리
"""

import os
import logging
import asyncio
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple
from datetime import datetime
import yaml
import re

# 모듈화된 컴포넌트 임포트
from .tts_models import (
    TTSResult, VoiceSettings, CustomCharacterSettings,
    VOICE_PRESETS, DEFAULT_CHARACTERS,
)
from .typecast_client import TypecastClient
from .discord_parser import DiscordCommandParser


class TTSBot:
    """TTS 봇 - 사용자 친화적 인터페이스"""

    def __init__(self, config_path: str = None):
        self.config = self._load_config(config_path)
        self.logger = logging.getLogger(__name__)

        # Typecast 클라이언트 초기화
        tts_config = self.config.get('tts', {})
        typecast_config = tts_config.get('typecast', {})

        api_key = os.getenv('TYPECAST_API_KEY') or typecast_config.get('api_key', '').replace('${TYPECAST_API_KEY}', '')
        default_voice_id = os.getenv('TYPECAST_VOICE_ID') or typecast_config.get('voice_id', '').replace('${TYPECAST_VOICE_ID}', '')

        if not api_key:
            raise ValueError("TYPECAST_API_KEY를 설정해주세요. (환경변수 또는 config.yaml)")

        if not default_voice_id:
            self.logger.warning("TYPECAST_VOICE_ID가 설정되지 않았습니다. get_voices()로 조회가 필요합니다.")

        self.client = TypecastClient(
            api_key=api_key,
            default_voice_id=default_voice_id,
            config=typecast_config
        )

        # 출력 디렉토리
        output_config = tts_config.get('output', {})
        self.output_dir = Path(output_config.get('dir', './output/tts/'))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Discord 명령어 파서
        self.parser = DiscordCommandParser()

        # 커스텀 캐릭터 파일 경로
        self.custom_characters_path = Path(__file__).parent / "custom_characters.yaml"
        self.custom_characters: Dict[str, CustomCharacterSettings] = {}
        self.default_character: Optional[str] = None
        self._load_custom_characters()

    def _load_custom_characters(self) -> None:
        """커스텀 캐릭터 파일 로드"""
        try:
            if self.custom_characters_path.exists():
                with open(self.custom_characters_path, 'r', encoding='utf-8') as f:
                    data = yaml.safe_load(f) or {}

                # 기본 캐릭터 로드
                self.default_character = data.get('default_character', None)

                characters_data = data.get('characters', {})
                for name, char_data in characters_data.items():
                    self.custom_characters[name] = CustomCharacterSettings.from_dict(name, char_data)

                self.logger.info(f"커스텀 캐릭터 {len(self.custom_characters)}개 로드 완료")
                if self.default_character:
                    self.logger.info(f"기본 캐릭터: {self.default_character}")
        except Exception as e:
            self.logger.error(f"커스텀 캐릭터 로드 실패: {e}")

    def _save_custom_characters(self) -> bool:
        """커스텀 캐릭터 파일 저장"""
        try:
            data = {
                'default_character': self.default_character,
                'characters': {
                    name: char.to_dict()
                    for name, char in self.custom_characters.items()
                }
            }

            with open(self.custom_characters_path, 'w', encoding='utf-8') as f:
                yaml.dump(data, f, allow_unicode=True, default_flow_style=False, sort_keys=False)

            self.logger.info(f"커스텀 캐릭터 {len(self.custom_characters)}개 저장 완료")
            return True
        except Exception as e:
            self.logger.error(f"커스텀 캐릭터 저장 실패: {e}")
            return False

    def set_default_character(self, name: Optional[str]) -> Tuple[bool, str]:
        """기본 캐릭터 설정"""
        if name is None or name.lower() == "해제":
            self.default_character = None
            if self._save_custom_characters():
                return True, "✅ 기본 캐릭터가 해제되었습니다."
            else:
                return False, "❌ 설정 저장 실패"

        if name not in self.custom_characters:
            return False, f"❌ 캐릭터 '{name}'을(를) 찾을 수 없습니다.\n`$캐릭터목록`으로 등록된 캐릭터를 확인하세요."

        self.default_character = name
        if self._save_custom_characters():
            return True, f"✅ 기본 캐릭터가 '{name}'(으)로 설정되었습니다.\n이제 접두사 없이 텍스트만 입력해도 '{name}' 캐릭터로 TTS가 생성됩니다."
        else:
            self.default_character = None
            return False, "❌ 설정 저장 실패"

    def get_default_character(self) -> Optional[str]:
        """현재 기본 캐릭터 반환"""
        return self.default_character

    def add_custom_character(
        self,
        name: str,
        voice_id: str,
        pitch: int = 0,
        speed: float = 1.0,
        tempo: float = 1.0,
        emotion: str = "normal",
        emotion_intensity: float = 1.0,
        model: str = "ssfm-v30",
        description: str = ""
    ) -> Tuple[bool, str]:
        """커스텀 캐릭터 추가"""
        if not name or not voice_id:
            return False, "❌ 캐릭터 이름과 voice_id는 필수입니다."

        if name in self.custom_characters:
            return False, f"❌ 캐릭터 '{name}'이(가) 이미 존재합니다. 삭제 후 다시 추가해주세요."

        self.custom_characters[name] = CustomCharacterSettings(
            voice_id=voice_id,
            pitch=pitch,
            speed=speed,
            tempo=tempo,
            emotion=emotion,
            emotion_intensity=emotion_intensity,
            model=model,
            description=description
        )

        if self._save_custom_characters():
            return True, f"✅ 캐릭터 '{name}' 추가 완료!\n" + self._format_character_info(name, self.custom_characters[name])
        else:
            del self.custom_characters[name]
            return False, "❌ 캐릭터 저장 실패"

    def remove_custom_character(self, name: str) -> Tuple[bool, str]:
        """커스텀 캐릭터 삭제"""
        if name not in self.custom_characters:
            return False, f"❌ 캐릭터 '{name}'을(를) 찾을 수 없습니다."

        del self.custom_characters[name]

        if self._save_custom_characters():
            return True, f"✅ 캐릭터 '{name}' 삭제 완료!"
        else:
            return False, "❌ 캐릭터 저장 실패"

    def list_custom_characters(self) -> str:
        """커스텀 캐릭터 목록 반환"""
        if not self.custom_characters:
            return "📝 저장된 커스텀 캐릭터가 없습니다.\n`$캐릭터추가` 명령어로 추가해주세요."

        msg = "📝 **커스텀 캐릭터 목록**\n```\n"
        for name, char in self.custom_characters.items():
            desc = char.description or "설명 없음"
            msg += f"• {name}: {desc}\n"
        msg += "```\n"
        msg += "사용법: `${캐릭터명} [텍스트]`\n"
        msg += "예시: `$부관 안녕하세요, 부관입니다.`"
        return msg

    def get_character_info(self, name: str) -> str:
        """특정 캐릭터 정보 반환"""
        if name not in self.custom_characters:
            return f"❌ 캐릭터 '{name}'을(를) 찾을 수 없습니다."

        char = self.custom_characters[name]
        return self._format_character_info(name, char)

    def _format_character_info(self, name: str, char: CustomCharacterSettings) -> str:
        """캐릭터 정보 포맷팅"""
        msg = f"🎭 **{name}**\n"
        msg += f"```\n"
        msg += f"Voice ID: {char.voice_id}\n"
        msg += f"피치: {char.pitch:+d}\n"
        msg += f"속도: {char.speed:.1f}x\n"
        msg += f"템포: {char.tempo:.1f}x\n"
        msg += f"감정: {char.emotion}\n"
        msg += f"감정강도: {char.emotion_intensity:.1f}\n"
        msg += f"모델: {char.model}\n"
        if char.description:
            msg += f"설명: {char.description}\n"
        msg += f"```\n"
        return msg

    def _load_config(self, config_path: str = None) -> Dict[str, Any]:
        """설정 파일 로드"""
        if not config_path:
            config_path = Path(__file__).parent / "config.yaml"

        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f)
        except Exception as e:
            self.logger = logging.getLogger(__name__)
            self.logger.warning(f"설정 파일 로드 실패: {e}. 기본값 사용.")
            return {}

    async def close(self):
        """리소스 정리"""
        await self.client.close()

    async def text_to_speech(
        self,
        text: str,
        title: str = None,
        settings: VoiceSettings = None,
        auto_save: bool = True
    ) -> TTSResult:
        """텍스트를 음성으로 변환"""
        formatted_text = self._format_text(text)

        result = await self.client.synthesize(
            text=formatted_text,
            settings=settings
        )

        if result.success and auto_save and result.audio_data:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            ext = result.format or "mp3"
            filename = f"{title or timestamp}.{ext}"
            output_path = self.output_dir / filename

            save_success = await self.client.download_audio(
                result.audio_data,
                str(output_path)
            )

            if save_success:
                result.audio_path = str(output_path)

        return result

    async def discord_command_to_speech(
        self,
        command: str,
        title: str = None
    ) -> TTSResult:
        """Discord 명령어를 파싱하여 TTS 생성"""
        command = command.strip()

        # $캐릭터명 명령어 파싱
        character_name, script_or_file = DiscordCommandParser.parse_character_command(command)

        if character_name:
            # 커스텀 캐릭터 확인
            if character_name in self.custom_characters:
                char = self.custom_characters[character_name]
                settings = char.to_voice_settings()

                # 파일 읽기 확인
                if script_or_file.startswith('파일:') or script_or_file.startswith('file:'):
                    file_match = re.match(r'^(?:파일|file):\s*(.+)$', script_or_file)
                    if file_match:
                        file_path = file_match.group(1).strip()
                        script = self._read_script_file(file_path)
                        if not script:
                            return TTSResult(
                                success=False,
                                error_message=f"파일을 읽을 수 없습니다: {file_path}"
                            )
                    else:
                        script = script_or_file
                else:
                    script = script_or_file

                if not script:
                    return TTSResult(
                        success=False,
                        error_message="대본이 비어있습니다."
                    )

                result = await self.text_to_speech(
                    text=script,
                    title=title or character_name,
                    settings=settings
                )
                result.metadata['character_name'] = character_name
                return result

            elif character_name in ['캐릭터추가', '캐릭터삭제', '캐릭터목록', '캐릭터정보', '기본캐릭터']:
                return TTSResult(
                    success=False,
                    error_message=f"'${character_name}' 명령어는 process_character_command()에서 처리하세요."
                )
            else:
                return TTSResult(
                    success=False,
                    error_message=f"캐릭터 '{character_name}'을(를) 찾을 수 없습니다.\n`$캐릭터목록`으로 등록된 캐릭터를 확인하세요."
                )

        # 기본 캐릭터가 설정되어 있고, 명령어가 $로 시작하지 않으면 기본 캐릭터 사용
        if self.default_character and not command.startswith('$'):
            char = self.custom_characters[self.default_character]
            settings = char.to_voice_settings()

            # 파일 읽기 확인
            if command.startswith('파일:') or command.startswith('file:'):
                file_match = re.match(r'^(?:파일|file):\s*(.+)$', command)
                if file_match:
                    file_path = file_match.group(1).strip()
                    script = self._read_script_file(file_path)
                    if not script:
                        return TTSResult(
                            success=False,
                            error_message=f"파일을 읽을 수 없습니다: {file_path}"
                        )
                else:
                    script = command
            else:
                script = command

            if not script:
                return TTSResult(
                    success=False,
                    error_message="대본이 비어있습니다."
                )

            result = await self.text_to_speech(
                text=script,
                title=title or self.default_character,
                settings=settings
            )
            result.metadata['character_name'] = self.default_character
            return result

        # 기존 형식 파싱
        settings, script = self.parser.parse(command)

        if not script:
            return TTSResult(
                success=False,
                error_message="대본이 비어있습니다."
            )

        # 캐릭터 ID 매핑
        if settings.voice_name and not settings.voice_id:
            voices = await self.client.get_voices()
            settings.voice_id = voices.get(settings.voice_name)

            if not settings.voice_id:
                self.logger.warning(f"캐릭터 '{settings.voice_name}'을(를) 찾을 수 없습니다. 기본 캐릭터 사용.")

        return await self.text_to_speech(
            text=script,
            title=title,
            settings=settings
        )

    def process_character_command(self, command: str) -> Optional[str]:
        """캐릭터 관리 명령어 처리"""
        command = command.strip()

        # $기본캐릭터
        if command.startswith('$기본캐릭터'):
            match = re.match(r'^\$기본캐릭터\s*(.*?)$', command)
            if match:
                name = match.group(1).strip()

                if not name:
                    if self.default_character:
                        char_info = self._format_character_info(self.default_character, self.custom_characters[self.default_character])
                        return f"🎭 **현재 기본 캐릭터**: {self.default_character}\n\n{char_info}"
                    else:
                        return "📝 현재 설정된 기본 캐릭터가 없습니다.\n`$기본캐릭터 [이름]`으로 설정하세요."

                success, msg = self.set_default_character(name)
                return msg
            return "사용법: `$기본캐릭터 [이름]` 또는 `$기본캐릭터 해제`"

        # $캐릭터추가
        if command.startswith('$캐릭터추가'):
            params, error = DiscordCommandParser.parse_character_add(command)
            if error:
                return f"❌ {error}"

            success, msg = self.add_custom_character(
                name=params['name'],
                voice_id=params['voice_id'],
                pitch=params.get('pitch', 0),
                speed=params.get('speed', 1.0),
                tempo=params.get('tempo', 1.0),
                emotion=params.get('emotion', 'normal'),
                emotion_intensity=params.get('emotion_intensity', 1.0),
                model=params.get('model', 'ssfm-v30'),
                description=params.get('description', '')
            )
            return msg

        # $캐릭터삭제
        elif command.startswith('$캐릭터삭제'):
            name, error = DiscordCommandParser.parse_character_delete(command)
            if error:
                return f"❌ {error}"

            if self.default_character == name:
                self.default_character = None
                self._save_custom_characters()

            success, msg = self.remove_custom_character(name)
            return msg

        # $캐릭터목록
        elif command.strip() in ['$캐릭터목록', '$캐릭터목록 ']:
            base_msg = self.list_custom_characters()
            if self.default_character:
                base_msg += f"\n\n🎭 **기본 캐릭터**: {self.default_character}"
            return base_msg

        # $캐릭터정보
        elif command.startswith('$캐릭터정보'):
            match = re.match(r'^\$캐릭터정보\s+(\S+)$', command)
            if match:
                return self.get_character_info(match.group(1))
            return "사용법: `$캐릭터정보 {이름}`"

        return None

    def _read_script_file(self, file_path: str) -> Optional[str]:
        """대본 파일 읽기"""
        try:
            path = Path(file_path)
            if not path.is_absolute():
                path = self.output_dir / file_path

            if not path.exists():
                workspace_path = Path('/Volumes/Core/workspace-dev') / file_path
                if workspace_path.exists():
                    path = workspace_path
                else:
                    return None

            with open(path, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except Exception as e:
            self.logger.error(f"파일 읽기 오류: {e}")
            return None

    async def script_to_speech(
        self,
        script: str,
        title: str = None,
        settings: VoiceSettings = None,
        split_by_sections: bool = True
    ) -> List[TTSResult]:
        """대본을 음성으로 변환 (섹션별 분할 가능)"""
        results = []

        if split_by_sections:
            sections = self._split_script(script)

            for i, section in enumerate(sections):
                section_title = f"{title}_{i+1:02d}" if title else None
                result = await self.text_to_speech(
                    text=section,
                    title=section_title,
                    settings=settings
                )
                results.append(result)

                if i < len(sections) - 1:
                    await asyncio.sleep(0.5)
        else:
            result = await self.text_to_speech(
                text=script,
                title=title,
                settings=settings
            )
            results.append(result)

        return results

    def _format_text(self, text: str) -> str:
        """텍스트 포맷팅 (TTS 친화적)"""
        formatted = ' '.join(text.split())
        formatted = formatted.replace('2천억', '이천억')
        formatted = formatted.replace('30%', '삼십퍼센트')
        formatted = formatted.replace('20배', '이십배')
        formatted = formatted.replace('25배', '이십오배')
        return formatted

    def _split_script(self, script: str) -> List[str]:
        """대본을 섹션별로 분할"""
        sections = script.strip().split('\n\n')
        sections = [s.strip() for s in sections if s.strip()]
        return sections

    @staticmethod
    def get_presets_help() -> str:
        """프리셋 도움말"""
        msg = "📝 **사용 가능한 프리셋**\n"
        msg += "```\n"
        for name, preset in VOICE_PRESETS.items():
            desc = f"감정: {preset.emotion}, 피치: {preset.pitch:+d}, 속도: {preset.speed:.1f}x"
            msg += f"- {name}: {desc}\n"
        msg += "```\n"
        msg += "사용 예: `프리셋: 뉴스앵커 [오늘의 뉴스입니다.]`"
        return msg

    @staticmethod
    def get_commands_help() -> str:
        """명령어 도움말"""
        msg = "🎤 **TTS 봇 명령어 가이드**\n\n"

        msg += "**🎭 커스텀 캐릭터 명령어**\n"
        msg += "```\n"
        msg += "${캐릭터명} [텍스트] → 커스텀 캐릭터로 TTS\n"
        msg += "${캐릭터명} 파일:script.txt → 파일 내용으로 TTS\n"
        msg += "$캐릭터추가 {이름} voice_id=xxx [옵션들...]\n"
        msg += "$캐릭터삭제 {이름}\n"
        msg += "$캐릭터목록\n"
        msg += "$캐릭터정보 {이름}\n"
        msg += "```\n\n"

        msg += "**⭐ 기본 캐릭터 명령어**\n"
        msg += "```\n"
        msg += "$기본캐릭터 {이름} → 기본 캐릭터 설정\n"
        msg += "$기본캐릭터 → 현재 기본 캐릭터 표시\n"
        msg += "$기본캐릭터 해제 → 기본 캐릭터 해제\n"
        msg += "```\n"
        msg += "기본 캐릭터 설정 후, 접두사 없이 텍스트만 입력해도 TTS 생성\n\n"

        msg += "**📝 캐릭터 추가 옵션**\n"
        msg += "```\n"
        msg += "voice_id=tc_xxx (필수)\n"
        msg += "pitch=0 (-12 ~ 12)\n"
        msg += "speed=1.0 (0.5 ~ 2.0)\n"
        msg += "tempo=1.0 (0.5 ~ 2.0)\n"
        msg += "emotion=normal (normal, happy, sad, angry...)\n"
        msg += "intensity=1.0 (0.0 ~ 2.0)\n"
        msg += "model=ssfm-v30 (v21, v30)\n"
        msg += "description=설명\n"
        msg += "```\n\n"

        msg += "**기본 사용**\n"
        msg += "```\n"
        msg += "[대본만 전송] → 기본 설정으로 변환\n"
        msg += "```\n\n"

        msg += "**파라미터 조절**\n"
        msg += "```\n"
        msg += "캐릭터: 수빈 [대본]\n"
        msg += "피치: 2 [대본]  (-12 ~ 12)\n"
        msg += "속도: 1.1 [대본]  (0.5 ~ 2.0)\n"
        msg += "감정: happy [대본]  (normal, happy, sad, angry, whisper)\n"
        msg += "강도: 1.5 [대본]  (0.0 ~ 2.0)\n"
        msg += "```\n\n"

        msg += "**프리셋 사용**\n"
        msg += "```\n"
        msg += "프리셋: 뉴스앵커 [대본]\n"
        msg += "프리셋: 친근한 [대본]\n"
        msg += "```\n\n"

        msg += "**복합 사용**\n"
        msg += "```\n"
        msg += "캐릭터: 수빈 피치: 2 속도: 1.1 [대본]\n"
        msg += "```"
        return msg

    @staticmethod
    def format_result_message(result: TTSResult) -> str:
        """결과를 사용자 친화적 메시지로 변환 (Discord용)"""
        if result.success:
            msg = "✅ **TTS 생성 완료**\n"
            msg += f"⏱️ 재생 시간: {result.duration:.1f}초\n"

            meta = result.metadata
            if meta:
                if meta.get('character_name'):
                    msg += f"🎭 캐릭터: {meta['character_name']}\n"
                if meta.get('voice_name'):
                    msg += f"🎭 보이스: {meta['voice_name']}\n"
                if meta.get('emotion'):
                    msg += f"😊 감정: {meta['emotion']}\n"
                if meta.get('pitch', 0) != 0:
                    msg += f"🎵 피치: {meta['pitch']:+d}\n"
                if meta.get('speed', 1.0) != 1.0:
                    msg += f"⚡ 속도: {meta['speed']:.2f}x\n"
                if meta.get('model'):
                    msg += f"🔧 모델: {meta['model']}\n"

            if result.audio_path:
                msg += f"📁 파일: `{Path(result.audio_path).name}`\n"

            return msg
        else:
            return f"❌ **TTS 생성 실패**\n오류: {result.error_message}"


# 편의 함수
async def generate_tts(
    text: str,
    title: str = None,
    settings: VoiceSettings = None
) -> TTSResult:
    """간단한 TTS 생성 함수"""
    bot = TTSBot()
    try:
        return await bot.text_to_speech(text, title, settings)
    finally:
        await bot.close()


async def generate_tts_from_discord(
    command: str,
    title: str = None
) -> TTSResult:
    """Discord 명령어로 TTS 생성"""
    bot = TTSBot()
    try:
        return await bot.discord_command_to_speech(command, title)
    finally:
        await bot.close()


# CLI 진입점
if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="TTS 봇 - Typecast API (공식 SDK)")
    parser.add_argument("text", nargs="?", help="변환할 텍스트 또는 명령어")
    parser.add_argument("--title", help="파일명")
    parser.add_argument("--preset", help="프리셋 이름")
    parser.add_argument("--character", help="캐릭터 이름")
    parser.add_argument("--pitch", type=int, help="피치 (-12 ~ 12)")
    parser.add_argument("--speed", type=float, help="속도 (0.5 ~ 2.0)")
    parser.add_argument("--emotion", help="감정")
    parser.add_argument("--intensity", type=float, help="감정 강도 (0.0 ~ 2.0)")
    parser.add_argument("--model", choices=["ssfm-v21", "ssfm-v30"], help="TTS 모델")
    parser.add_argument("--output", help="출력 디렉토리")
    parser.add_argument("--help-commands", action="store_true", help="명령어 도움말")
    parser.add_argument("--help-presets", action="store_true", help="프리셋 도움말")
    parser.add_argument("--list-voices", action="store_true", help="캐릭터 목록 조회")

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )

    async def main():
        if args.help_commands:
            print(TTSBot.get_commands_help())
            return

        if args.help_presets:
            print(TTSBot.get_presets_help())
            return

        if args.list_voices:
            bot = TTSBot()
            try:
                voices = await bot.client.get_voices()
                print("🎭 **사용 가능한 캐릭터**")
                for name, voice_id in voices.items():
                    print(f"  - {name} (ID: {voice_id})")
            finally:
                await bot.close()
            return

        if not args.text:
            parser.print_help()
            return

        bot = TTSBot()
        try:
            if args.output:
                bot.output_dir = Path(args.output)

            settings = VoiceSettings()

            if args.preset and args.preset in VOICE_PRESETS:
                preset = VOICE_PRESETS[args.preset]
                settings.pitch = preset.pitch
                settings.speed = preset.speed
                settings.tempo = preset.tempo
                settings.emotion = preset.emotion
                settings.emotion_intensity = preset.emotion_intensity
                settings.model = preset.model

            if args.character:
                settings.voice_name = args.character
                voices = await bot.client.get_voices()
                settings.voice_id = voices.get(args.character)

            if args.pitch is not None:
                settings.pitch = args.pitch

            if args.speed is not None:
                settings.speed = args.speed

            if args.emotion:
                settings.emotion = args.emotion

            if args.intensity is not None:
                settings.emotion_intensity = args.intensity

            if args.model:
                settings.model = args.model

            result = await bot.text_to_speech(
                text=args.text,
                title=args.title,
                settings=settings
            )

            print(TTSBot.format_result_message(result))
        finally:
            await bot.close()

    asyncio.run(main())
