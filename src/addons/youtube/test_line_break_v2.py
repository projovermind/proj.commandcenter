#!/usr/bin/env python3
"""
줄바꿈 처리 - 문장 단위 처리
"""

import json
import re
from openai import OpenAI


def load_keys():
    """API 키 로드"""
    with open('/Volumes/Core/Vault/hivemind/💻 Projects/Project Overmind/src/config/zhipu_keys.json') as f:
        data = json.load(f)
    return data['keys'], data.get('base_url', 'https://open.bigmodel.cn/api/paas/v4/')


def line_break_sentence(sentence: str, client: OpenAI) -> str:
    """문장 단위 줄바꿈"""
    prompt = f"""다음 문장을 Vrew 자막용으로 줄바꿈하세요.

## 규칙
1. 한글=1자, 영어/숫자/공백/점=0.5자
2. 줄 길이: **6~19자**
3. **의미 단위**로 분할 (조사/어미/구두점 기준)

## 예시
문장: "하이닉스가 미친 듯이 날뛰고 있습니다."
결과:
하이닉스가 미친 듯이
날뛰고 있습니다.

## 문장
{sentence}

## 결과 (줄바꿈된 텍스트만):"""

    response = client.chat.completions.create(
        model="glm-4.5-air",
        messages=[{"role": "user", "content": prompt}],
        max_tokens=2048
    )
    
    return response.choices[0].message.content.strip() or sentence


def line_break(text: str) -> str:
    """전체 텍스트 줄바꿈 (문장 단위)"""
    keys, base_url = load_keys()
    client = OpenAI(api_key=keys[0], base_url=base_url)
    
    # 문장 단위 분할 (마침표, 느낌표, 물음표 기준)
    sentences = re.split(r'([.!?]+\s*)', text)
    
    results = []
    for i in range(0, len(sentences), 2):
        sentence = sentences[i]
        if i + 1 < len(sentences):
            sentence += sentences[i + 1]  # 구두점 포함
        
        if sentence.strip():
            print(f"[처리 중] {sentence[:30]}...")
            processed = line_break_sentence(sentence, client)
            results.append(processed)
    
    return '\n'.join(results)


def count_chars(text: str) -> float:
    """문자 수 계산"""
    count = 0.0
    for char in text:
        if '\uAC00' <= char <= '\uD7A3':
            count += 1.0
        elif '\u1100' <= char <= '\u11FF' or '\u3130' <= char <= '\u318F':
            count += 1.0
        else:
            count += 0.5
    return count


def calculate_similarity(text1: str, text2: str) -> float:
    """라인 단위 일치율 계산"""
    lines1 = [l.strip() for l in text1.strip().split('\n') if l.strip()]
    lines2 = [l.strip() for l in text2.strip().split('\n') if l.strip()]
    
    if not lines1 or not lines2:
        return 0.0
    
    # 각 라인의 trailing space 제거
    lines1 = [l.rstrip() for l in lines1]
    lines2 = [l.rstrip() for l in lines2]
    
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
    # 파일 경로
    original_path = "/Users/subinggrae/.openclaw/media/inbound/f3432559-7ad8-4316-801c-889b9258014c.txt"
    sample_path = "/Users/subinggrae/.openclaw/media/inbound/17d6d096-6756-460b-924a-f66f35485058.txt"
    
    # 읽기
    with open(original_path, 'r', encoding='utf-8') as f:
        original = f.read()
    
    with open(sample_path, 'r', encoding='utf-8') as f:
        sample = f.read()
    
    # 처리
    print("=" * 70)
    print("줄바꿈 테스트 (문장 단위)")
    print("=" * 70)
    print("\n[1] LLM 처리 중...")
    processed = line_break(original)
    
    # 일치율
    print("\n[2] 일치율 계산 중...")
    similarity = calculate_similarity(processed, sample)
    
    print(f"\n📊 일치율: {similarity * 100:.2f}%")
    
    # 저장
    output_path = "/tmp/line_break_output.txt"
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write(processed)
    print(f"📁 출력 저장: {output_path}")
    
    # 상세 비교
    print("\n" + "=" * 70)
    print("상세 비교 (처음 20줄)")
    print("=" * 70)
    
    processed_lines = [l for l in processed.split('\n') if l.strip()]
    sample_lines = [l for l in sample.split('\n') if l.strip()]
    
    for i in range(min(20, len(processed_lines), len(sample_lines))):
        p = processed_lines[i]
        s = sample_lines[i]
        match = "✓" if p == s else "✗"
        p_count = count_chars(p)
        s_count = count_chars(s)
        print(f"{match} [{i+1:2d}] 생성({p_count:5.1f}자): {p}")
        if p != s:
            print(f"     샘플({s_count:5.1f}자): {s}")
    
    # 총 라인 수
    print(f"\n총 라인 수: 생성 {len(processed_lines)}개, 샘플 {len(sample_lines)}개")
    
    return similarity


if __name__ == "__main__":
    similarity = test()
    if similarity >= 0.95:
        print(f"\n✅ 목표 달성! 일치율: {similarity * 100:.2f}%")
    else:
        print(f"\n❌ 목표 미달성. 일치율: {similarity * 100:.2f}% (목표: 95%)")
