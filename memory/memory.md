# CommandCenter 메모리

## 프로젝트 정체
- **역할**: 유튜브 영상 제작 자동화
- **Discord 채널**: 
  - `#🎬커맨드센터-라우터` (1479000426832592997)
  - `#📝대본-제작` (1479009057946861697, Overmind 서버)
  - `#📺유튜브-주제` (1478998563617902663, Overmind 서버)

## 에드온 구조
```
src/addons/
├── kling_video/      # Kling AI 영상 생성
├── runway_video/     # Runway 영상 생성
├── youtube/          # 유튜브 채널 운영
└── youtube_topics/   # 주제 추천 (gpt-4o-mini)
```

## 워크플로우
1. **주제 선정** (07:00 KST) → youtube_topics
2. **대본 작성** → script_writer (개발 중)
3. **프롬프트화** → kling_video (`$프롬프트화 [대본]`)
4. **영상 생성** → `$영상 [대본]` (Kling API)
5. **업로드** → youtube

## Python 환경
- venv: `/Volumes/Core/Vault/💻 Projects/Project Overmind/.venv/bin/python`
- (향후 분리 필요)

## Kling API 설정
- 토큰: `bots/projovermind/config.json`
- 채널: `#🎬영상-소스-제작` (1477360698043531316)

## 연동
- **Overmind** → 투자 데이터 제공 (db/, reports/)
- **Dropship** → 메시지 브릿지
