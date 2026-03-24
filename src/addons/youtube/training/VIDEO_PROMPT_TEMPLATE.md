# 영상 프롬프트 템플릿 (주식/경제 뉴스 스타일)

## 기본 원칙

**화풍**: 테란 스타일의 산업적/기계적 미학 (색상: 금속성 회색, 주황색 조명, 파란색 홀로그램)
**내용**: 실제 주식/경제 뉴스처럼 전문적인 비주얼

---

## 🎨 스타일 가이드

### 화풍 요소 (Terran Aesthetic)
- **색상**: 금속성 회색 (#4A5568), 주황색 조명 (#F97316), 파란색 홀로그램 (#3B82F6)
- **텍스처**: 금속, 콘크리트, 홀로그램 디스플레이
- **조명**: 산업적 조명, 네온 효과

### 내용 요소 (Financial Content)
- **차트**: 주식 차트, 기술적 분석, 수요/공급 그래프
- **데이터**: 실시간 시황, 거래량, 밸류에이션
- **환경**: 뉴스 스튜디오, 트레이딩 플로어, 데이터 센터

---

## 📹 프롬프트 템플릿

### 1. 주가 상승/폭등
```
Professional financial news studio with holographic stock charts, explosive upward trending graph in center, real-time market data displays, modern business aesthetic with industrial metallic design elements, orange and blue holographic lighting, clean minimal UI, sharp focus on data visualization
```

### 2. 주가 하락/급락
```
Modern trading floor with falling stock charts, downward trending graphs on multiple screens, red warning indicators, professional business environment with industrial design aesthetic, metallic surfaces, holographic data displays, urgent atmosphere
```

### 3. 기업/산업 분석
```
High-tech manufacturing facility with holographic production data, assembly line visualization, supply chain graphics, professional industrial documentary style, metallic textures, blue holographic overlays, clean corporate aesthetic
```

### 4. 수요/공급
```
Supply and demand visualization with holographic charts, real-time inventory levels, production capacity graphs, professional economic analysis aesthetic, industrial design elements, metallic surfaces, data-driven visuals
```

### 5. 경쟁/시장 점유율
```
Market share comparison with holographic pie charts, competitive landscape visualization, business strategy graphics, professional corporate presentation style, industrial aesthetic, clean data visualization
```

### 6. 밸류에이션/재무 분석
```
Financial analysis dashboard with holographic metrics, P/E ratio charts, revenue growth graphs, professional investment analysis aesthetic, modern business environment, metallic design, clean UI
```

### 7. 뉴스/공시
```
Breaking news studio with holographic ticker tape, real-time announcement graphics, professional broadcast aesthetic, industrial design elements, orange breaking news banner, clean modern look
```

### 8. 글로벌 시장
```
Global market overview with holographic world map, international trade flows, currency exchange rates, professional financial news aesthetic, industrial design, multiple data streams
```

---

## 🎯 키워드 매핑

### 주식/경제 키워드 → 프롬프트 요소

| 키워드 | 프롬프트 요소 |
|--------|--------------|
| 주가 상승 | "explosive upward trending graph", "bull market visualization" |
| 주가 하락 | "falling stock charts", "bear market graphics" |
| 수요 폭발 | "demand surge visualization", "supply shortage graphics" |
| 독점 | "monopoly visualization", "market dominance graphics" |
| 기술 우위 | "technological leadership graphics", "innovation metrics" |
| 경쟁사 | "competitor comparison charts", "market share battle" |
| 밸류에이션 | "valuation metrics dashboard", "P/E ratio visualization" |
| 리스크 | "risk assessment graphics", "warning indicators" |
| 인간지표 | "market sentiment indicators", "retail investor activity" |

---

## 📝 사용 예시

### Before (게임 같음)
```
StarCraft Remastered gameplay screenshot, Terran Command Center in foreground, explosive upward stock graph in background tactical display
```

### After (전문적인 주식 뉴스)
```
Professional financial news studio with holographic stock charts, explosive upward trending graph in center, real-time market data displays, modern business aesthetic with industrial metallic design elements, orange and blue holographic lighting, clean minimal UI
```

---

## 🔧 구현 방법

### 1. 자동 프롬프트 생성 함수

```python
def generate_video_prompt(concept: str, context: str) -> str:
    """대본 키워드 → 영상 프롬프트 자동 생성"""
    
    # 기본 스타일
    base_style = "professional financial news aesthetic with industrial metallic design"
    
    # 개념별 프롬프트 요소
    concept_prompts = {
        "주가상승": "holographic stock charts, explosive upward trending graph",
        "주가하락": "falling stock charts, downward trending graphs",
        "수요폭발": "demand surge visualization, supply shortage graphics",
        "독점": "monopoly visualization, market dominance graphics",
        # ... 추가
    }
    
    # 최종 프롬프트 조합
    prompt = f"{base_style}, {concept_prompts.get(concept, '')}, {context}"
    
    return prompt
```

### 2. 대본 → 프롬프트 매핑

```python
def map_script_to_prompts(script: str) -> List[str]:
    """대본 분석 → 프롬프트 리스트 생성"""
    
    prompts = []
    
    # 키워드 분석
    if "상승" in script or "급등" in script:
        prompts.append("주가상승")
    if "하락" in script or "급락" in script:
        prompts.append("주가하락")
    # ... 추가
    
    return prompts
```

---

## 다음 단계

1. **키워드 사전 확장**: 더 많은 경제/주식 용어 추가
2. **프롬프트 템플릿 고도화**: 세부 상황별 템플릿 추가
3. **자동화**: 대본 → 프롬프트 자동 변환 시스템 구축

원하는 방향으로 수정해주세요!
