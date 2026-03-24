# TTS 봇 - Typecast API

고품질 한국어 TTS(Typecast)를 Discord/YouTube 대본에 적용하는 에드온

## 기능

- 🎭 **다양한 캐릭터**: 남성/여성/특수 음성 지원
- 🎚️ **세밀한 조절**: 피치, 속도, 템포, 볼륨 조절
- 😊 **감정 표현**: 미리 정의된 감정 또는 커스텀 감정 프롬프트
- 📦 **프리셋**: 뉴스 앵커, 친근한, 차분한 등 상황별 프리셋
- 💬 **Discord 친화적**: 명령어 파싱으로 쉬운 사용
- ⚡ **비동기 처리**: 빠른 응답과 백그라운드 처리

## 설치

### 1. 환경변수 설정

```bash
# Typecast API 키
export TYPECAST_API_KEY="your_api_key_here"

# 기본 캐릭터 ID (선택)
export TYPECAST_ACTOR_ID="your_default_actor_id"
```

### 2. 의존성 설치

```bash
pip install aiohttp pyyaml
```

## 사용법

### 기본 사용

```python
from tts_typecast import TTSBot, VoiceSettings

async def main():
    bot = TTSBot()
    
    # 기본 설정으로 TTS 생성
    result = await bot.text_to_speech(
        "안녕하세요. 테스트입니다.",
        title="test"
    )
    
    if result.success:
        print(f"성공! 파일: {result.audio_path}")
    else:
        print(f"실패: {result.error_message}")
```

### Discord 명령어

```
# 기본 사용
[대본만 전송]

# 캐릭터 설정
캐릭터: 수빈 [안녕하세요]

# 파라미터 조절
피치: 2 [대본입니다]        # -12 ~ 12
속도: 1.1 [대본입니다]      # 0.5 ~ 2.0
감정: happy [대본입니다]    # neutral, happy, sad, angry

# 프리셋 사용
프리셋: 뉴스앵커 [속보입니다]
프리셋: 친근한 [반갑습니다]

# 복합 사용
캐릭터: 수빈 피치: 2 속도: 1.1 [테스트 대본]
```

### Python API

```python
from tts_typecast import TTSBot, VoiceSettings, VOICE_PRESETS

bot = TTSBot()

# 1. 기본 설정
result = await bot.text_to_speech("대본")

# 2. 커스텀 설정
settings = VoiceSettings(
    actor_id="actor_123",
    pitch=3,
    speed=1.2,
    emotion="happy"
)
result = await bot.text_to_speech("대본", settings=settings)

# 3. 프리셋 사용
preset = VOICE_PRESETS["뉴스앵커"]
result = await bot.text_to_speech("대본", settings=preset)

# 4. Discord 명령어 파싱
result = await bot.discord_command_to_speech(
    "캐릭터: 수빈 피치: 2 [안녕하세요]"
)

# 5. 대본 분할
results = await bot.script_to_speech(
    "첫 번째 문단\n\n두 번째 문단",
    title="script",
    split_by_sections=True
)
```

## 프리셋

| 프리셋 | 설명 | 피치 | 속도 | 감정 |
|--------|------|------|------|------|
| **뉴스앵커** | 명확하고 권위 있게 | +2 | 1.1 | neutral |
| **친근한** | 밝고 친근하게 | +1 | 0.95 | happy |
| **차분한** | 차분하고 안정되게 | -1 | 0.9 | neutral |
| **흥미진진** | 에너지 넘치게 | +2 | 1.2 | happy |
| **감성적** | 감성 깊고 부드럽게 | -2 | 0.85 | sad |
| **긴급속보** | 절박하고 빠르게 | +3 | 1.3 | neutral |
| **기본** | 기본 설정 | 0 | 1.0 | neutral |

## 파라미터

### 피치 (pitch)
- 범위: -12 ~ 12
- 음수: 낮은 목소리
- 양수: 높은 목소리
- 1 = 반음(semitone) 1개

### 속도 (speed)
- 범위: 0.5 ~ 2.0
- 0.5: 2배 빠르게
- 1.0: 보통 속도
- 1.5: 1.5배 느리게
- 2.0: 2배 느리게

### 템포 (tempo)
- 범위: 0.5 ~ 2.0
- 1.0: 보통
- 2.0: 2배 빠르게

### 볼륨 (volume)
- 범위: 0 ~ 200
- 100: 기본 볼륨

### 감정 (emotion)
- `neutral`: 중립
- `happy`: 행복
- `sad`: 슬픔
- `angry`: 분노

## CLI 사용

```bash
# 기본 사용
python tts_typecast.py "안녕하세요"

# 프리셋 사용
python tts_typecast.py "속보입니다" --preset 뉴스앵커

# 파라미터 조절
python tts_typecast.py "대본" --pitch 2 --speed 1.1 --emotion happy

# 캐릭터 지정
python tts_typecast.py "대본" --character 수빈

# 도움말
python tts_typecast.py --help-commands
python tts_typecast.py --help-presets
python tts_typecast.py --list-actors
```

## Discord 봇 연동 예시

```python
import discord
from discord.ext import commands
from tts_typecast import TTSBot

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)
tts_bot = TTSBot()

@bot.command(name='tts')
async def tts_command(ctx, *, text: str):
    """TTS 생성 명령어"""
    # 처리 중 메시지
    msg = await ctx.send("🎤 음성 생성 중...")
    
    # TTS 생성
    result = await tts_bot.discord_command_to_speech(text)
    
    # 결과 전송
    if result.success:
        await msg.edit(content=TTSBot.format_result_message(result))
        
        # 파일 전송
        if result.audio_path:
            await ctx.send(file=discord.File(result.audio_path))
    else:
        await msg.edit(content=f"❌ 오류: {result.error_message}")

@bot.command(name='프리셋')
async def preset_help(ctx):
    """프리셋 도움말"""
    await ctx.send(TTSBot.get_presets_help())

@bot.command(name='명령어')
async def commands_help(ctx):
    """명령어 도움말"""
    await ctx.send(TTSBot.get_commands_help())

bot.run('YOUR_DISCORD_BOT_TOKEN')
```

## 테스트

```bash
# 단위 테스트 실행
python test_tts_typecast.py

# pytest 사용
pytest test_tts_typecast.py -v

# 통합 테스트 (API 키 필요)
TYPECAST_API_KEY=xxx TYPECAST_ACTOR_ID=xxx pytest test_tts_typecast.py -m integration
```

## 설정 파일 (config.yaml)

```yaml
tts:
  provider: "typecast"
  typecast:
    api_key: "${TYPECAST_API_KEY}"
    actor_id: "${TYPECAST_ACTOR_ID}"
    model_version: "latest"
    default_emotion: "neutral"
    audio_format: "mp3"
    hd_quality: true
    default_speed: 1.0
    default_volume: 100
  output:
    dir: "./output/tts/"
    filename_template: "{timestamp}_{title}.mp3"
```

## API 제한사항

- **텍스트 길이**: 350자 이하 권장
- **오디오 길이**: 최대 60초 (max_seconds로 조절)
- **다운로드 링크**: 24시간 후 만료

## 에러 처리

```python
result = await bot.text_to_speech("대본")

if not result.success:
    print(f"에러: {result.error_message}")
    
    # 일반적인 에러
    # - "텍스트가 비어있습니다"
    # - "음성 합성 요청 실패"
    # - "음성 합성 시간 초과"
    # - "API 오류: ..."
```

## 로깅

```python
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
```

## 라이선스

MIT License

## 참고

- [Typecast API 문서](https://docs.typecast.ai/)
- [Typecast 웹 콘솔](https://biz.typecast.ai)
