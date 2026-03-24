"""
TTS 봇 테스트
Typecast API 연동 테스트 (공식 SDK 기반, Mock 사용)
"""

import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path
import sys

# 모듈 경로 추가
sys.path.insert(0, str(Path(__file__).parent))

from tts_typecast import (
    TTSBot, TypecastClient, DiscordCommandParser,
    VoiceSettings, TTSResult, VOICE_PRESETS
)
from typecast import TTSResponse


class TestVoiceSettings:
    """VoiceSettings 테스트"""
    
    def test_default_settings(self):
        """기본 설정 테스트"""
        settings = VoiceSettings()
        
        assert settings.pitch == 0
        assert settings.speed == 1.0
        assert settings.tempo == 1.0
        assert settings.volume == 100
        assert settings.emotion == "normal"
        assert settings.model == "ssfm-v30"
    
    def test_custom_settings(self):
        """커스텀 설정 테스트"""
        settings = VoiceSettings(
            pitch=5,
            speed=1.2,
            tempo=1.1,
            volume=120,
            emotion="happy",
            model="ssfm-v21"
        )
        
        assert settings.pitch == 5
        assert settings.speed == 1.2
        assert settings.tempo == 1.1
        assert settings.volume == 120
        assert settings.emotion == "happy"
        assert settings.model == "ssfm-v21"
    
    def test_to_dict(self):
        """딕셔너리 변환 테스트"""
        settings = VoiceSettings(
            voice_id="test_id",
            pitch=3,
            speed=1.1
        )
        
        d = settings.to_dict()
        
        assert d['voice_id'] == "test_id"
        assert d['pitch'] == 3
        assert d['speed'] == 1.1
    
    def test_get_model(self):
        """TTSModel 변환 테스트"""
        from typecast.models.tts import TTSModel
        
        settings_v21 = VoiceSettings(model="ssfm-v21")
        assert settings_v21.get_model() == TTSModel.SSFM_V21
        
        settings_v30 = VoiceSettings(model="ssfm-v30")
        assert settings_v30.get_model() == TTSModel.SSFM_V30
    
    def test_get_emotion_preset(self):
        """감정 프리셋 변환 테스트"""
        # 영어 감정
        settings = VoiceSettings(emotion="happy")
        assert settings.get_emotion_preset() == "happy"
        
        # 한국어 감정
        settings_kr = VoiceSettings(emotion="밝은")
        assert settings_kr.get_emotion_preset() == "happy"
        
        settings_kr2 = VoiceSettings(emotion="중립")
        assert settings_kr2.get_emotion_preset() == "normal"


class TestDiscordCommandParser:
    """DiscordCommandParser 테스트"""
    
    def test_parse_simple_text(self):
        """단순 텍스트 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("안녕하세요")
        
        assert script == "안녕하세요"
        assert settings.pitch == 0
        assert settings.speed == 1.0
    
    def test_parse_with_character(self):
        """캐릭터 설정 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("캐릭터: 수빈 [안녕하세요]")
        
        assert settings.voice_name == "수빈"
        assert "안녕하세요" in script
    
    def test_parse_with_pitch(self):
        """피치 설정 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("피치: 5 [대본입니다]")
        
        assert settings.pitch == 5
        assert "대본입니다" in script
    
    def test_parse_with_speed(self):
        """속도 설정 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("속도: 1.5 대본입니다")
        
        assert settings.speed == 1.5
    
    def test_parse_with_preset(self):
        """프리셋 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("프리셋: 뉴스앵커 [속보입니다]")
        
        # 뉴스앵커 프리셋 확인
        assert settings.pitch == VOICE_PRESETS["뉴스앵커"].pitch
        assert settings.speed == VOICE_PRESETS["뉴스앵커"].speed
        assert settings.emotion == VOICE_PRESETS["뉴스앵커"].emotion
        assert "속보입니다" in script
    
    def test_parse_with_multiple_params(self):
        """복합 파라미터 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("캐릭터: 수빈 피치: 3 속도: 1.2 [테스트 대본]")
        
        assert settings.voice_name == "수빈"
        assert settings.pitch == 3
        assert settings.speed == 1.2
        assert "테스트 대본" in script
    
    def test_parse_with_emotion(self):
        """감정 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("감정: happy [행복한 소식]")
        
        assert settings.emotion == "happy"
    
    def test_parse_korean_emotion(self):
        """한국어 감정 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("감정: 밝은 [밝은 소식]")
        
        assert settings.emotion == "happy"
    
    def test_parse_with_intensity(self):
        """감정 강도 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("강도: 1.5 [대본]")
        
        assert settings.emotion_intensity == 1.5
    
    def test_parse_with_model(self):
        """모델 파싱"""
        parser = DiscordCommandParser()
        settings, script = parser.parse("모델: ssfm-v21 [대본]")
        
        assert settings.model == "ssfm-v21"
    
    def test_pitch_clamping(self):
        """피치 범위 제한 테스트"""
        parser = DiscordCommandParser()
        
        # 최대값 초과
        settings1, _ = parser.parse("피치: 100 [대본]")
        assert settings1.pitch == 12
        
        # 최소값 미만
        settings2, _ = parser.parse("피치: -100 [대본]")
        assert settings2.pitch == -12
    
    def test_speed_clamping(self):
        """속도 범위 제한 테스트"""
        parser = DiscordCommandParser()
        
        # 최대값 초과
        settings1, _ = parser.parse("속도: 5.0 [대본]")
        assert settings1.speed == 2.0
        
        # 최소값 미만
        settings2, _ = parser.parse("속도: 0.1 [대본]")
        assert settings2.speed == 0.5


class TestTypecastClient:
    """TypecastClient 테스트 (SDK 기반)"""
    
    @pytest.mark.asyncio
    async def test_synthesize_empty_text(self):
        """빈 텍스트 처리"""
        client = TypecastClient(
            api_key="test_key",
            default_voice_id="test_voice"
        )
        
        result = await client.synthesize("")
        
        assert not result.success
        assert "비어있습니다" in result.error_message
    
    @pytest.mark.asyncio
    async def test_synthesize_success(self):
        """음성 합성 성공 (Mock)"""
        client = TypecastClient(
            api_key="test_key",
            default_voice_id="test_voice"
        )
        
        # Mock SDK response
        mock_response = TTSResponse(
            audio_data=b"fake_audio_data",
            duration=5.0,
            format="mp3"
        )
        
        with patch.object(client, '_get_client') as mock_get_client:
            mock_sdk_client = AsyncMock()
            mock_sdk_client.text_to_speech = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_sdk_client
            
            result = await client.synthesize("테스트 텍스트")
            
            assert result.success
            assert result.audio_data == b"fake_audio_data"
            assert result.duration == 5.0
            assert result.format == "mp3"
    
    @pytest.mark.asyncio
    async def test_synthesize_with_custom_settings(self):
        """커스텀 설정으로 합성"""
        client = TypecastClient(
            api_key="test_key",
            default_voice_id="test_voice"
        )
        
        settings = VoiceSettings(
            pitch=3,
            speed=1.2,
            emotion="happy",
            emotion_intensity=1.5
        )
        
        mock_response = TTSResponse(
            audio_data=b"fake_audio_data",
            duration=3.0,
            format="mp3"
        )
        
        with patch.object(client, '_get_client') as mock_get_client:
            mock_sdk_client = AsyncMock()
            mock_sdk_client.text_to_speech = AsyncMock(return_value=mock_response)
            mock_get_client.return_value = mock_sdk_client
            
            result = await client.synthesize("테스트", settings=settings)
            
            assert result.success
            # SDK가 올바른 인자로 호출되었는지 확인
            mock_sdk_client.text_to_speech.assert_called_once()
            request = mock_sdk_client.text_to_speech.call_args[0][0]
            assert request.voice_id == "test_voice"
            assert request.output.audio_pitch == 3


class TestTTSBot:
    """TTSBot 테스트"""
    
    @pytest.mark.asyncio
    async def test_text_to_speech(self):
        """텍스트 → 음성 변환"""
        with patch('tts_typecast.TTSBot.__init__', return_value=None):
            bot = TTSBot()
            bot.client = MagicMock()
            bot.output_dir = Path("/tmp/tts_test")
            bot.logger = MagicMock()
            
            # Mock 설정
            bot.client.synthesize = AsyncMock(return_value=TTSResult(
                success=True,
                audio_data=b"fake_audio",
                duration=3.5,
                format="mp3"
            ))
            bot.client.download_audio = AsyncMock(return_value=True)
            bot._format_text = lambda x: x
            
            result = await bot.text_to_speech("테스트 텍스트", auto_save=True)
            
            assert result.success
    
    @pytest.mark.asyncio
    async def test_discord_command_to_speech(self):
        """Discord 명령어 처리"""
        with patch('tts_typecast.TTSBot.__init__', return_value=None):
            bot = TTSBot()
            bot.client = MagicMock()
            bot.output_dir = Path("/tmp/tts_test")
            bot.logger = MagicMock()
            bot.parser = DiscordCommandParser()
            
            # Mock 설정
            bot.client.get_voices = AsyncMock(return_value={"수빈": "voice_123"})
            bot.client.synthesize = AsyncMock(return_value=TTSResult(
                success=True,
                audio_data=b"fake_audio",
                duration=2.0,
                format="mp3"
            ))
            bot.client.download_audio = AsyncMock(return_value=True)
            bot._format_text = lambda x: x
            
            result = await bot.discord_command_to_speech("캐릭터: 수빈 [안녕하세요]")
            
            assert result.success
    
    def test_format_result_message_success(self):
        """성공 메시지 포맷팅"""
        result = TTSResult(
            success=True,
            audio_data=b"fake",
            audio_path="/tmp/test.mp3",
            duration=5.5,
            format="mp3",
            metadata={
                'voice_name': '수빈',
                'emotion': 'happy',
                'pitch': 2,
                'speed': 1.1,
                'model': 'ssfm-v30'
            }
        )
        
        msg = TTSBot.format_result_message(result)
        
        assert "✅" in msg
        assert "5.5초" in msg
        assert "수빈" in msg
        assert "happy" in msg
        assert "ssfm-v30" in msg
    
    def test_format_result_message_failure(self):
        """실패 메시지 포맷팅"""
        result = TTSResult(
            success=False,
            error_message="API 오류"
        )
        
        msg = TTSBot.format_result_message(result)
        
        assert "❌" in msg
        assert "API 오류" in msg
    
    def test_get_presets_help(self):
        """프리셋 도움말"""
        msg = TTSBot.get_presets_help()
        
        assert "프리셋" in msg
        assert "뉴스앵커" in msg
        assert "친근한" in msg
    
    def test_get_commands_help(self):
        """명령어 도움말"""
        msg = TTSBot.get_commands_help()
        
        assert "명령어" in msg
        assert "캐릭터" in msg
        assert "피치" in msg
        assert "모델" in msg


class TestVoicePresets:
    """프리셋 테스트"""
    
    def test_presets_exist(self):
        """프리셋 존재 확인"""
        assert "뉴스앵커" in VOICE_PRESETS
        assert "친근한" in VOICE_PRESETS
        assert "차분한" in VOICE_PRESETS
        assert "기본" in VOICE_PRESETS
    
    def test_preset_values(self):
        """프리셋 값 확인"""
        # 뉴스앵커
        preset = VOICE_PRESETS["뉴스앵커"]
        assert preset.pitch == 2
        assert preset.speed == 1.1
        assert preset.model == "ssfm-v30"
        
        # 친근한
        preset = VOICE_PRESETS["친근한"]
        assert preset.emotion == "happy"
        
        # 차분한
        preset = VOICE_PRESETS["차분한"]
        assert preset.pitch == -1


# 통합 테스트 (실제 API 키 필요)
@pytest.mark.integration
class TestIntegration:
    """통합 테스트"""
    
    @pytest.mark.asyncio
    async def test_real_synthesis(self):
        """실제 합성 테스트 (API 키 필요)"""
        import os
        
        api_key = os.getenv('TYPECAST_API_KEY')
        voice_id = os.getenv('TYPECAST_VOICE_ID')
        
        if not api_key or not voice_id:
            pytest.skip("TYPECAST_API_KEY 또는 TYPECAST_VOICE_ID가 설정되지 않음")
        
        bot = TTSBot()
        try:
            result = await bot.text_to_speech(
                "안녕하세요. 테스트입니다.",
                title="test"
            )
            
            assert result.success
            assert result.audio_data is not None
        finally:
            await bot.close()


if __name__ == "__main__":
    # 간단한 테스트 실행
    print("=== VoiceSettings 테스트 ===")
    test = TestVoiceSettings()
    test.test_default_settings()
    test.test_custom_settings()
    test.test_to_dict()
    test.test_get_model()
    test.test_get_emotion_preset()
    print("✅ 통과\n")
    
    print("=== DiscordCommandParser 테스트 ===")
    test = TestDiscordCommandParser()
    test.test_parse_simple_text()
    test.test_parse_with_character()
    test.test_parse_with_pitch()
    test.test_parse_with_speed()
    test.test_parse_with_preset()
    test.test_parse_with_multiple_params()
    test.test_pitch_clamping()
    test.test_speed_clamping()
    test.test_parse_with_model()
    print("✅ 통과\n")
    
    print("=== 프리셋 테스트 ===")
    test = TestVoicePresets()
    test.test_presets_exist()
    test.test_preset_values()
    print("✅ 통과\n")
    
    print("=== TTSBot 메시지 포맷팅 테스트 ===")
    test = TestTTSBot()
    test.test_format_result_message_success()
    test.test_format_result_message_failure()
    test.test_get_presets_help()
    test.test_get_commands_help()
    print("✅ 통과\n")
    
    print("🎉 모든 테스트 통과!")
