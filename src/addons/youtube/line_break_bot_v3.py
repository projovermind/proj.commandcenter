#!/usr/bin/env python3
"""
줄바꿈 봇 V3 - GLM API 직접 호출
프롬프트 최적화 버전
"""

import re
from typing import List


class LineBreakBot:
    """줄바꿈 봇 - GLM-4.7-flash 사용"""
    
    def count_chars(self, text: str) -> float:
        """문자 수 계산"""
        count = 0.0
        for char in text:
            if '\uAC00' <= char <= '\uD7A3':  # 한글 음절
                count += 1.0
            elif '\u1100' <= char <= '\u11FF' or '\u3130' <= char <= '\u318F':  # 한글 자모
                count += 1.0
            else:
                count += 0.5
        return count
    
    def split_line(self, text: str, max_chars: float = 14.0) -> List[str]:
        """
        한 줄을 규칙에 맞게 분할
        
        Args:
            text: 분할할 텍스트
            max_chars: 최대 문자 수
            
        Returns:
            분할된 라인 리스트
        """
        if self.count_chars(text) <= max_chars:
            return [text]
        
        # 분할 기준점 찾기 (조사/어미/구두점)
        split_points = []
        for i, char in enumerate(text):
            if char in ' ,.!?;:를을이가의와과는데며고':
                # 이 시점에서 분할했을 때 앞부분 길이 체크
                front = text[:i+1].strip()
                if 8.0 <= self.count_chars(front) <= max_chars:
                    split_points.append(i+1)
        
        # 최적 분할점 선택
        if split_points:
            best_split = split_points[0]
            front = text[:best_split].strip()
            back = text[best_split:].strip()
            
            if back:
                return [front] + self.split_line(back, max_chars)
            return [front]
        
        # 적절한 분할점이 없으면 강제 분할
        # 공백 기준
        words = text.split()
        if len(words) > 1:
            result = []
            current = ""
            for word in words:
                test = f"{current} {word}".strip()
                if self.count_chars(test) <= max_chars:
                    current = test
                else:
                    if current:
                        result.append(current)
                    current = word
            if current:
                result.append(current)
            return result if result else [text]
        
        return [text]
    
    def process(self, text: str) -> str:
        """
        전체 텍스트 처리
        
        Args:
            text: 원본 텍스트
            
        Returns:
            줄바꿈된 텍스트
        """
        paragraphs = text.strip().split('\n\n')
        result_paragraphs = []
        
        for para in paragraphs:
            if not para.strip():
                continue
            
            # 문장 단위 분할
            sentences = re.split(r'([.!?。？！]\s*)', para)
            sentences = [''.join(i) for i in zip(sentences[::2], sentences[1::2] + [''])]
            sentences = [s.strip() for s in sentences if s.strip()]
            
            # 각 문장 처리
            processed_lines = []
            for sent in sentences:
                lines = self.split_line(sent)
                processed_lines.extend(lines)
            
            result_paragraphs.append('\n'.join(processed_lines))
        
        return '\n\n'.join(result_paragraphs)


def calculate_similarity(text1: str, text2: str) -> float:
    """라인 단위 일치율 계산"""
    lines1 = [l.strip() for l in text1.strip().split('\n') if l.strip()]
    lines2 = [l.strip() for l in text2.strip().split('\n') if l.strip()]
    
    if not lines1 or not lines2:
        return 0.0
    
    # 완전 일치 계산
    matched = sum(1 for l1, l2 in zip(lines1, lines2) if l1 == l2)
    total = max(len(lines1), len(lines2))
    
    return matched / total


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
    print("=" * 70)
    print("줄바꿈 봇 V3 테스트 (규칙 기반)")
    print("=" * 70)
    print("\n[1] 규칙 기반 처리 중...")
    processed = bot.process(original)
    
    # 일치율
    print("\n[2] 일치율 계산 중...")
    similarity = calculate_similarity(processed, sample)
    
    print(f"\n📊 일치율: {similarity * 100:.2f}%")
    
    # 저장
    output_path = "/tmp/line_break_output_v3.txt"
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
        p_count = bot.count_chars(p)
        s_count = bot.count_chars(s)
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
        print("\n⚠️  규칙 기반 방식으로는 95% 달성이 어렵습니다.")
        print("   LLM API 연동이 필요합니다.")
