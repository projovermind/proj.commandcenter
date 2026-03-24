# YouTube Addon

프로젝트 오버마인드 유튜브 채널 운영 자동화 에드온

## 🎯 목표

부관(Hivemind)이 초월체(Overmind)의 리포트를 선별하여 유튜브 콘텐츠로 변환

## 📺 콘텐츠 유형

1. **테시스 (Thesis)** - 10~15분 심층 분석
2. **인사이트 (Insight)** - 5~8분 시장 분석
3. **밸류체인 (Value Chain)** - 8~12분 산업 분석
4. **긴급뉴스** - 3~5분 속보
5. **종목 리포트** - 7~10분 기업 분석

## 🛠️ 기능

### Phase 1 (MVP)
- [ ] 리포트 → 영상 대본 변환
- [ ] 콘텐츠 선별 로직
- [ ] 기본 썸네일 텍스트 생성

### Phase 2
- [ ] 자동 업로드 스케줄링
- [ ] 조회수/반응 추적
- [ ] 피드백 루프 (댓글 분석)

### Phase 3
- [ ] AI 음성 합성 (TTS)
- [ ] 자동 영상 편집 템플릿
- [ ] 쇼츠 생성

## 🎨 컨셉

```
🧠 초월체 (Overmind)
    ↓ 정보 수집/분석/테시스 생성
📋 부관 (Hivemind)
    ↓ 선별 & 전달
👥 사령관 (구독자들)
```

### 시그니처 요소
- 인트로: "부관입니다. 초월체로부터 [주제] 정보가 도착했습니다."
- 아웃트로: "사령관님, 다음 보고까지 건승하십시오."
- BGM: SF/우주 느낌 앰비언트

## 📁 구조

```
youtube/
├── __init__.py
├── config.yaml          # 설정
├── content_selector.py  # 리포트 → 영상 후보 선별
├── script_generator.py  # 영상 대본 생성
├── thumbnail_gen.py     # 썸네일 생성
├── upload_scheduler.py  # 업로드 일정 관리
├── analytics_tracker.py # 조회수/반응 추적
└── templates/           # 대본 템플릿
    ├── thesis.txt
    ├── insight.txt
    └── ...
```

## 🔗 연동

- 메인 파이프라인: `src/pipeline/`에서 리포트 수신
- 데이터베이스: `src/db/thesis_reports/`에서 테시스 로드
- Discord: #🔬오버마인드-유튜브-에드온 채널
