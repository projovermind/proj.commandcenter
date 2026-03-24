"""
Typecast API 클라이언트 — 공식 SDK 래퍼
음성 목록 조회, TTS 합성, 오디오 저장
"""

import logging
from pathlib import Path
from typing import Optional, List, Dict, Any

from typecast import AsyncTypecast, TTSRequest, LanguageCode
from typecast.models.tts import TTSModel, Output, Prompt
from typecast.models.voices import VoicesV2Filter, GenderEnum
from typecast.exceptions import (
    TypecastError, BadRequestError, UnauthorizedError,
    PaymentRequiredError, RateLimitError,
)

from .tts_models import TTSResult, VoiceSettings


class TypecastClient:
    """Typecast API 클라이언트 (공식 SDK 사용)"""

    def __init__(self, api_key: str, default_voice_id: str, config: Dict[str, Any] = None):
        self.api_key = api_key
        self.default_voice_id = default_voice_id
        self.config = config or {}
        self.logger = logging.getLogger(__name__)
        self._voices_cache: Dict[str, str] = {}
        self._voices_detail_cache: Dict[str, Dict] = {}
        self._client: Optional[AsyncTypecast] = None
        self.model = self.config.get('model', 'ssfm-v30')
        self.audio_format = self.config.get('audio_format', 'mp3')

    async def _get_client(self) -> AsyncTypecast:
        if self._client is None:
            self._client = AsyncTypecast(api_key=self.api_key)
        return self._client

    async def close(self):
        if self._client:
            await self._client.__aexit__(None, None, None)
            self._client = None

    async def get_voices(
        self, force_refresh: bool = False, model: str = None, gender: str = None
    ) -> Dict[str, str]:
        if not force_refresh and self._voices_cache:
            return self._voices_cache

        client = await self._get_client()
        try:
            filter_params = {}
            if model:
                filter_params['model'] = TTSModel.SSFM_V21 if model == "ssfm-v21" else TTSModel.SSFM_V30
            if gender:
                gender_map = {
                    "남성": GenderEnum.MALE, "male": GenderEnum.MALE,
                    "여성": GenderEnum.FEMALE, "female": GenderEnum.FEMALE,
                }
                if gender.lower() in gender_map:
                    filter_params['gender'] = gender_map[gender.lower()]

            filter_obj = VoicesV2Filter(**filter_params) if filter_params else None
            voices = await client.voices_v2(filter_obj)

            self._voices_cache = {}
            for voice in voices:
                name = voice.voice_name
                voice_id = voice.voice_id
                if voice_id:
                    self._voices_cache[name] = voice_id
                    self._voices_detail_cache[voice_id] = {
                        'name': name,
                        'gender': voice.gender.value if voice.gender else None,
                        'age': voice.age.value if voice.age else None,
                        'use_cases': voice.use_cases,
                        'models': [m.model_id for m in voice.models] if voice.models else []
                    }

            self.logger.info(f"캐릭터 {len(self._voices_cache)}개 로드 완료")
            return self._voices_cache
        except Exception as e:
            self.logger.error(f"캐릭터 목록 조회 오류: {e}")
            return {}

    async def get_voice_emotions(self, voice_id: str) -> List[str]:
        return ["normal", "happy", "sad", "angry", "whisper", "toneup", "tonedown"]

    async def synthesize(self, text: str, settings: VoiceSettings = None) -> TTSResult:
        if not text or not text.strip():
            return TTSResult(success=False, error_message="텍스트가 비어있습니다.")

        if settings is None:
            settings = VoiceSettings(voice_id=self.default_voice_id)
        if not settings.voice_id:
            settings.voice_id = self.default_voice_id

        if len(text) > 2000:
            self.logger.warning(f"텍스트가 깁니다 ({len(text)}자). 분할을 권장합니다.")

        try:
            client = await self._get_client()
            output = Output(
                volume=settings.volume, audio_pitch=settings.pitch,
                audio_tempo=settings.tempo, audio_format=self.audio_format
            )
            prompt = Prompt(
                emotion_preset=settings.get_emotion_preset(),
                emotion_intensity=settings.emotion_intensity
            )
            request = TTSRequest(
                text=text, voice_id=settings.voice_id,
                model=settings.get_model(), language=LanguageCode.KOR,
                prompt=prompt, output=output
            )
            response = await client.text_to_speech(request)

            return TTSResult(
                success=True, audio_data=response.audio_data,
                duration=response.duration, format=response.format,
                metadata={'text_length': len(text), **settings.to_dict()}
            )
        except PaymentRequiredError:
            self.logger.error("Typecast 크레딧이 부족합니다")
            return TTSResult(success=False, error_message="API 크레딧이 부족합니다")
        except UnauthorizedError:
            self.logger.error("Typecast API 인증 실패")
            return TTSResult(success=False, error_message="API 인증 실패")
        except RateLimitError:
            self.logger.error("Typecast API 속도 제한")
            return TTSResult(success=False, error_message="API 속도 제한에 걸렸습니다. 잠시 후 다시 시도해주세요.")
        except BadRequestError as e:
            self.logger.error(f"잘못된 요청: {e}")
            return TTSResult(success=False, error_message=f"잘못된 요청: {str(e)}")
        except TypecastError as e:
            self.logger.error(f"Typecast API 오류: {e}")
            return TTSResult(success=False, error_message=f"API 오류: {str(e)}")
        except Exception as e:
            self.logger.error(f"Typecast API 예상치 못한 오류: {e}", exc_info=True)
            return TTSResult(success=False, error_message=f"예상치 못한 오류: {str(e)}")

    async def download_audio(self, audio_data: bytes, output_path: str) -> bool:
        try:
            Path(output_path).parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(audio_data)
            self.logger.info(f"오디오 파일 저장 완료: {output_path}")
            return True
        except Exception as e:
            self.logger.error(f"파일 저장 오류: {e}", exc_info=True)
            return False
