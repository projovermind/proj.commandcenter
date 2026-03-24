#!/usr/bin/env python3
"""
줄바꿈 봇 V2 - OpenClaw Gateway 사용
95% 이상 일치율 목표
"""

import os
import requests
from typing import Tuple


class LineBreakBot:
    """줄바꿈 봇 - OpenClaw Gateway 버전"""
    
    def __init__(self):
        # Z.AI 직접 API 사용 (새로운 키)
        self.api_base = "https://api.z.ai/api/coding/paas/v4"
        self.api_key = "9735628aad5b4d509108382e06fb59f0.hL8oLxHUbldcHrJE"
        self.model = "glm-4.7-flashx"  # GLM-4.7-flashX
        
    def count_chars(self, text: str) -> float:
        """문자 수 계산 (한글=1, 기타=0.5)"""
        count = 0.0
        for char in text:
            if '\uAC00' <= char <= '\uD7A3':  # 한글 음절
                count += 1.0
            elif '\u1100' <= char <= '\u11FF' or '\u3130' <= char <= '\u318F':  # 한글 자모
                count += 1.0
            else:
                count += 0.5
        return count
    
    def process(self, text: str) -> str:
        """LLM을 사용한 줄바꿈 처리"""
        prompt = f"""다음 텍스트를 Vrew 자막용으로 줄바꿈해주세요.

## 규칙
1. **문자 카운팅**: 한글=1자, 영어/숫자/공백/점=0.5자
2. **줄 길이**: 8~14자 범위 (절대 14자 초과 금지)
3. **분할 기준**: 조사/어미/구두점 기준
4. **빈 줄**: 문단 구분 유지
5. **금지**: 단어 중간 분할 (HBM3E → HBM, 3E ❌)

## 분할 예시
- "하이닉스가 미친 듯이" (9자) ✓
- "날뛰고 있습니다." (8자) ✓
- "12단 HBM3E의" (5자) ✓
- "엔비디아 테스트를 통과하면" (12자) ✓

## 원본
{text}

## 출력
줄바꿈된 텍스트만 출력:"""

        try:
            print(f"[DEBUG] API 호출 시작...")
            response = requests.post(
                f"{self.api_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.1,
                    "max_tokens": 4096
                },
                timeout=120
            )
            
            print(f"[DEBUG] 응답 상태: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                content = result.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
                print(f"[DEBUG] 추출된 내용 길이: {len(content)} 자")
                return content if content else text
            else:
                print(f"API 오류: {response.status_code}")
                print(f"응답: {response.text}")
                return text
                
        except Exception as e:
            print(f"처리 중 오류: {e}")
            return text


def calculate_similarity(text1: str, text2: str) -> float:
    """라인 단위 일치율 계산"""
    lines1 = [l.strip() for l in text1.strip().split('\n') if l.strip()]
    lines2 = [l.strip() for l in text2.strip().split('\n') if l.strip()]
    
    if not lines1 or not lines2:
        return 0.0
    
    # 유사도 계산 (순서 고려)
    total_lines = max(len(lines1), len(lines2))
    matched = 0
    i, j = 0, 0
    
    while i < len(lines1) and j < len(lines2):
        if lines1[i] == lines2[j]:
            matched += 1
            i += 1
            j += 1
        elif i + 1 < len(lines1) and lines1[i + 1] == lines2[j]:
            i += 1
        elif j + 1 < len(lines2) and lines1[i] == lines2[j + 1]:
            j += 1
        else:
            i += 1
            j += 1
    
    return matched / total_lines


def test():
    """테스트"""
    bot = LineBreakBot()
    
    # 파일 경로
    original_path = "/Users/subinggrae/.openclaw/media/inbound/f3432559-7ad8-4316-801c-889b9258014c.txt"
    sample_path = "/Users/subinggrae/.openclaw/media/inbound/17d6d096-6756-460b-924a-f66f35485058.txt"
    
    # 읽기
    with open(original_path, 'r', encoding='utf-8') as f:
        original = f.read()
    
    with open(sample_path, 'r', encoding='utf-8') as f:
        sample = f.read()
    
    # 처리
    print("=" * 60)
    print("줄바꿈 봇 V2 테스트")
    print("=" * 60)
    print("\n[1] LLM 처리 중...")
    processed = bot.process(original)
    
    # 일치율
    print("\n[2] 일치율 계산 중...")
    similarity = calculate_similarity(processed, sample)
    
    print(f"\n📊 일치율: {similarity * 100:.2f}%")
    
    # 저장
    output_path = "/tmp/line_break_output_v2.txt"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(processed)
    print(f"📁 출력 저장: {output_path}")
    
    # 상세 비교
    print("\n" + "=" * 60)
    print("상세 비교 (처음 15줄)")
    print("=" * 60)
    
    processed_lines = [l for l in processed.split('\n') if l.strip()]
    sample_lines = [l for l in sample.split('\n') if l.strip()]
    
    for i in range(min(15, len(processed_lines), len(sample_lines))):
        p = processed_lines[i]
        s = sample_lines[i]
        match = "✓" if p == s else "✗"
        p_count = bot.count_chars(p)
        s_count = bot.count_chars(s)
        print(f"{match} [{i+1:2d}] 생성({p_count:4.1f}자): {p}")
        print(f"     샘플({s_count:4.1f}자): {s}")
    
    return similarity


if __name__ == "__main__":
    similarity = test()
    if similarity >= 0.95:
        print(f"\n✅ 목표 달성! 일치율: {similarity * 100:.2f}%")
    else:
        print(f"\n❌ 목표 미달성. 일치율: {similarity * 100:.2f}% (목표: 95%)")
