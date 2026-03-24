# CommandCenter

유튜브 영상 제작 자동화 프로젝트

## 개요
CommandCenter는 AI 기반 유튜브 콘텐츠 제작을 자동화하는 시스템입니다.

## 에드온
| 에드온 | 기능 | 상태 |
|--------|------|------|
| kling_video | Kling AI 영상 생성 | ✅ |
| runway_video | Runway 영상 생성 | ✅ |
| youtube | 유튜브 채널 운영 | ✅ |
| youtube_topics | 주제 추천 (gpt-4o-mini) | ✅ |
| script_writer | 대본 작성 (예정) | 🚧 |

## Discord 채널
- `#🎬커맨드센터-라우터` (1479000426832592997) — dev.router
- `#📝대본-제작` (1479009057946861697) — commandcenter.script_writer
- `#📺유튜브-주제` (1478998563617902663) — 유튜브 주제 추천

## 워크플로우
1. **주제 선정** → youtube_topics 에드온 (매일 7시 KST)
2. **대본 작성** → script_writer 에드온
3. **프롬프트화** → kling_video 에드온
4. **영상 생성** → Kling/Runway API
5. **업로드** → youtube 에드온

## 연동 프로젝트
- **Project Overmind** → 투자 분석 데이터 제공
- **Dropship** → 메시지 브릿지
