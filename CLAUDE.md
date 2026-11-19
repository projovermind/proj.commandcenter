# CommandCenter

## 개요
YouTube 콘텐츠 제작 자동화 시스템. 주제 선정 → 대본 → AI 영상 프롬프트 → 영상 생성 → TTS/자막. Project Overmind의 투자 데이터를 영상 콘텐츠로 변환.

## 기술 스택
- **언어**: Python 3.11+ (비동기 asyncio)
- **LLM**: Zhipu AI (GLM) + OpenAI GPT fallback, 키 풀 로테이션
- **영상 API**: Kling AI (text-to-video, JWT 인증), Runway ML Gen-3 Alpha
- **비동기**: aiohttp (병렬 영상 생성)
- **의존성**: Overmind venv, LLM 클라이언트, API 키, 투자 데이터

## 프로젝트 구조
```
CommandCenter/src/
├── utils/              # Overmind 연동 (prompt_loader, llm_client, config, logger)
└── addons/
    ├── kling_video/    # Kling AI 텍스트→영상
    ├── runway_video/   # Runway ML 영상
    ├── youtube/        # 대본, TTS, 자막, 줄바꿈, 프롬프트
    └── youtube_topics/ # 일일 주제 추천 (data_collector, topic_scorer)
```

## Overmind 연동
CommandCenter는 Project Overmind에 의존합니다:
- **Python venv**: `/Volumes/Core/Vault/hivemind/💻 Projects/Project Overmind/.venv/`
- **LLM 유틸**: `utils.llm_client` (Claude Code CLI 단일 백엔드 / Max 구독 OAuth)
  - 모델은 pinned ID 대신 별칭(`opus`/`sonnet`/`haiku`) 사용 — CLI가 항상 최신 세대로 해석
  - `src/utils/__init__.py` 가 Overmind 경로를 **상대적으로** 유도하고 `utils` 패키지
    검색 경로를 확장해 위임한다. 절대경로를 다시 하드코딩하지 말 것
- **프롬프트**: `CommandCenter/config/prompts/` (로컬 우선) → Overmind fallback
- **투자 데이터**: `db/` (레이어 리포트, 테시스, 매크로 데이터)
- **API 키**: `.env`, `src/config/secrets.json`
- **캐릭터 DB**: `db/video_characters.json`

### 크로스-프로젝트 수정 권한
- utils/llm_client.py, utils/config.py — 버그 수정, 기능 보완 허용
- config/secrets.json — API 키 관리 허용
- db/ — 읽기 자유, 쓰기 주의
- Overmind 공유 리소스 수정 시 양쪽 테스트 확인 필요

## 빌드 & 실행
```bash
cd "/Volumes/Core/Vault/hivemind/💻 Projects/CommandCenter/src"
source "/Volumes/Core/Vault/hivemind/💻 Projects/Project Overmind/.venv/bin/activate"

# YouTube Topics 일일 추천
python -m addons.youtube_topics.addon --dry-run

# Kling Video 프롬프트 생성
python addons/kling_video/addon.py --mode prompt --script "대본 텍스트"

# Kling Video 영상 생성
python addons/kling_video/addon.py --mode video --script "프롬프트 포함 대본"
```

## 에이전트 구성
| 에이전트 | 역할 |
|----------|------|
| cc_planner | 콘텐츠 기획/태스크 관리 |
| cc_router | 태스크 라우팅 |
| cc_script | 대본 작성 |
| cc_video | 영상 생성 (Kling/Runway) |
| cc_tts | TTS/자막 처리 |
| cc_topics | 주제 추천 |

## 코드 스타일
- 한국어 주석, 타입 힌트 사용
- 로깅: Python logging 또는 Overmind get_logger
- 에러 처리: graceful fallback (LLM 실패 → 규칙 기반, 파일 없음 → 빈 dict)
- import 패턴: 모든 addon 파일이 `CommandCenter/src`를 sys.path에 추가, `import utils`로 Overmind 경로 초기화

## 회귀 방지 시스템 (필수 준수)

### 구성 요소
| 구성 요소 | 파일 | 역할 |
|-----------|------|------|
| conftest.py | `tests/conftest.py` | Discord/LLM/config 외부 의존성 mock |
| 스모크 테스트 34개 | `tests/test_smoke.py` | 5개 카테고리 검증 (< 10초) |

### 테스트 카테고리
- **P1** 임포트 검증 (8개) — 모든 에드온 모듈 import 확인
- **P2** 함수 시그니처 (6개) — 파라미터 이름/개수 변경 탐지
- **P3** NoneType 방어 (7개) — None 값 전달 시 크래시 방지
- **P4** Discord 전송 계약 (3개) — 메시지 구조 검증
- **P5** Re-export 계약 (3개) — utils 래퍼 동작 검증

### 에이전트 행동 규칙
0. **검증 없는 결과 반환 금지** — 코드 수정/생성 후 반드시 테스트를 실행하고 통과해야 결과를 반환할 수 있음
1. 코드 수정 후 반드시 `cd src && pytest tests/test_smoke.py -x -q` 실행하여 검증
2. 함수 시그니처 변경 시 → `test_smoke.py`도 함께 업데이트
3. Overmind 공유 리소스 수정 시 Overmind 스모크 테스트도 확인

## 주의사항
- 반드시 Overmind venv 활성화 후 실행
- Zhipu AI 키는 `zhipu_keys.json`에서 로테이션 관리
- 영상 데이터 흐름: Overmind db/ → youtube_topics(주제) → youtube(대본) → kling_video(영상)
