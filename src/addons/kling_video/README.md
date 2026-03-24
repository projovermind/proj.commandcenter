# Kling Video Generator Addon

Discord 채널에서 대본을 입력받아 5초 영상을 자동 생성하는 애드온입니다.

## 기능

- 🎬 **자동 영상 생성**: 대본 입력 시 Kling API를 호출하여 5초 영상 생성
- 🧠 **지능형 분석**: 카테고리 분류, 감정 분석, 프롬프트 자동 생성
- 📊 **다양한 주제 지원**: 주식, 거시경제, 지정학, 규제, 섹터 등
- 🎨 **일관된 스타일**: 2D isometric game UI, 64-bit pixel art

## 사용법

### 1. 의존성 설치

```bash
pip install -r requirements.txt
```

### 2. Python 스크립트 실행

```python
from addon import KlingVideoGenerator

generator = KlingVideoGenerator()

script = """
하이닉스가 미친 듯이 날뛰고 있습니다.
HBM은 AI 돌릴 때 반드시 필요한 메모리입니다.
하이닉스가 HBM 물량을 독점 공급하고 있습니다.
"""

results = generator.process_script(script)
```

### 3. 결과 확인

영상은 `/tmp/` 폴더에 저장됩니다:
- `kling_video_01.mp4`
- `kling_video_02.mp4`
- ...

## 워크플로우

```
대본 입력 (35자 기준 분할)
  ↓
카테고리 분류 (STOCK, SECTOR, MACRO 등)
  ↓
감정 분석 (celebration/warning/neutral)
  ↓
프롬프트 생성 (2D isometric game UI)
  ↓
Kling API 호출 (5초 영상)
  ↓
다운로드 (/tmp/kling_video_*.mp4)
```

## 지원 카테고리

1. **STOCK** - 개별 종목 (하이닉스, 삼성전자, Apple 등)
2. **SECTOR** - 섹터/산업 (반도체, AI, 금융 등)
3. **MACRO** - 거시경제 (GDP, 인플레이션, 금리 등)
4. **GEOPOLITICS** - 지정학 (전쟁, 무역전쟁, 제재 등)
5. **REGULATION** - 법/규제 (반독점, 세금, 프라이버시 등)
6. **SENTIMENT** - 시장 심리 (공포/탐욕, 버블 등)
7. **STRATEGY** - 투자 전략 (밸류에이션, 기술적 분석 등)
8. **COMMODITY** - 원자재 (원유, 금, 곡물 등)
9. **CRYPTO** - 암호화폐 (비트코인, 이더리움 등)
10. **REAL_ESTATE** - 부동산 (주택, REITs 등)

## API 설정

- **Endpoint**: `https://api-singapore.klingai.com/v1/videos/text2video`
- **인증**: JWT (Access Key + Secret Key)
- **Duration**: 5초
- **Aspect Ratio**: 16:9

## 프롬프트 템플릿

```
2D isometric game UI showing [scene],
[main object] with [details],
[action 1], [action 2], [action 3],
[atmosphere],
top-down view, 64-bit pixel art style, no text or numbers, pure visual elements only
```

## 에러 처리

- JWT 토큰 만료 시 자동 갱신
- 영상 생성 실패 시 스킵
- 타임아웃 (최대 5분 대기)

## 파일 구조

```
kling_video/
├── addon.py            # 메인 로직
├── requirements.txt    # 의존성
└── README.md          # 문서
```

## 향후 개선사항

- [ ] Discord 봇 연동 (자동 메시지 감지)
- [ ] 배치 처리 (여러 대본 동시 처리)
- [ ] Google Drive 업로드 (10초 영상용)
- [ ] SQLite DB (생성 이력 관리)
