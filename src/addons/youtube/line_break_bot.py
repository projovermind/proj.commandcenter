#!/usr/bin/env python3
"""
줄바꿈 봇 - 유튜브 대본 줄바꿈 자동화
샘플 학습 기반 정밀 분할
"""

import re
import sys
from pathlib import Path
from typing import List, Tuple, Optional

# CommandCenter/src를 path에 추가
_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401
from utils.llm_client import call_llm, LLMModel
from utils.prompt_loader import get_prompt


class LineBreakBot:
    """줄바꿈 봇 - 샘플 학습 기반"""
    
    # 샘플에서 추출한 분할 예시 (학습 데이터)
    SAMPLE_SPLITS = [
        # 원본 -> 분할된 형태
        ("하이닉스가 미친 듯이 날뛰고 있습니다.", ["하이닉스가 미친 듯이", "날뛰고 있습니다."]),
        ("이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데,", 
         ["이렇게 하이닉스의 주가가", "미친 듯이 오르는 이유는", "HBM에 있는데,"]),
        ("이 HBM은 AI칩에 반드시 필요한 칩입니다.",
         ["이 HBM은 AI칩에", "반드시 필요한 칩입니다."]),
        ("이 중에서도 하이닉스는 'HBM3E 12단' 제품을 세계 최초로 양산하는 데 성공한 반면,",
         ["이 중에서도 하이닉스는", "'HBM3E 12단' 제품을", "세계 최초로 양산하는 데 성공한 반면,"]),
        ("경쟁사인 삼성전자는 아직까진 이 기술력이 부족한 상황입니다.",
         ["경쟁사인 삼성전자는", "아직까진 이 기술력이", "부족한 상황입니다."]),
    ]
    
    def __init__(self,
                 model: str = None,
                 api_base: str = None,
                 api_key: str = None,
                 use_llm: bool = True):
        self.model = model or LLMModel.FAST
        self.use_llm = use_llm
    
    def count_chars(self, text: str) -> float:
        """문자 수 계산"""
        count = 0.0
        for char in text:
            if '\uAC00' <= char <= '\uD7A3':
                count += 1.0
            elif char.isalpha() or char.isdigit() or char in ' .,!?;:':
                count += 0.5
            elif '\u1100' <= char <= '\u11FF' or '\u3130' <= char <= '\u318F':
                count += 1.0
            else:
                count += 0.5
        return count
    
    def process_with_llm(self, text: str) -> str:
        """LLM 기반 줄바꿈 처리"""
        if not self.use_llm:
            return self._rule_based_process(text)

        # 샘플 예시 포함 프롬프트
        examples = "\n".join([
            f"원본: {orig}\n분할: {' / '.join(splits)}\n"
            for orig, splits in self.SAMPLE_SPLITS[:3]
        ])

        prompt = get_prompt("youtube_addon", "line_break_user").format(
            examples=examples,
            text=text,
        )

        try:
            content = call_llm(
                user_prompt=prompt,
                system=get_prompt("youtube_addon", "line_break_system"),
                model=self.model,
                max_tokens=8192
            )

            if content and len(content.strip()) > 50:
                return content.strip()
            else:
                return self._rule_based_process(text)

        except Exception as e:
            print(f"[ERROR] {e}")
            return self._rule_based_process(text)
    
    def _rule_based_process(self, text: str) -> str:
        """규칙 기반 처리"""
        paragraphs = re.split(r'\n\s*\n', text)
        results = []
        
        for para in paragraphs:
            if not para.strip():
                continue
            
            # 줄바꿈 제거하고 합치기
            para = ' '.join(para.split())
            
            # 문장 분리
            sentences = re.split(r'(?<=[.!?])\s+', para)
            
            lines = []
            for sent in sentences:
                if not sent:
                    continue
                
                # 분할
                split_lines = self._split_sentence(sent)
                lines.extend(split_lines)
            
            results.append('\n'.join(lines))
        
        return '\n\n'.join(results)
    
    def _split_sentence(self, sentence: str) -> List[str]:
        """문장 분할"""
        results = []
        remaining = sentence.strip()
        
        while remaining:
            count = self.count_chars(remaining)
            
            if count <= 16:  # 약간 여유
                results.append(remaining)
                break
            
            # 분할점 찾기
            pos = self._find_split(remaining)
            
            if pos and pos < len(remaining):
                first = remaining[:pos].strip()
                second = remaining[pos:].strip()
                
                if first:
                    results.append(first)
                remaining = second
            else:
                results.append(remaining)
                break
        
        return results
    
    def _find_split(self, text: str) -> Optional[int]:
        """분할점 찾기"""
        # 샘플에서 많이 나오는 분할점 패턴
        patterns = [
            (r'는데,\s*', 100), (r'인데,\s*', 100),
            (r'때문에\s*', 95), (r'있기 때문에\s*', 95),
            (r'은\s+', 90), (r'는\s+', 90), (r'이\s+', 90), (r'가\s+', 90),
            (r'을\s+', 85), (r'를\s+', 85), (r'에\s+', 85),
            (r'도\s+', 80), (r'만\s+', 80),
            (r'고\s+', 75), (r'며\s+', 75),
        ]
        
        best_pos = None
        best_score = -1
        
        for pattern, priority in patterns:
            for match in re.finditer(pattern, text):
                pos = match.end()
                first = text[:pos].strip()
                count = self.count_chars(first)
                
                if 6 <= count <= 18:
                    score = priority
                    if 8 <= count <= 14:
                        score += 50
                    elif count > 14:
                        score -= 20
                    
                    if score > best_score:
                        best_score = score
                        best_pos = pos
        
        return best_pos
    
    def process(self, text: str) -> str:
        """전체 처리"""
        if self.use_llm:
            return self.process_with_llm(text)
        else:
            return self._rule_based_process(text)


def calculate_similarity(text1: str, text2: str) -> Tuple[float, dict]:
    """유사도 계산"""
    lines1 = [l.strip() for l in text1.strip().split('\n') if l.strip()]
    lines2 = [l.strip() for l in text2.strip().split('\n') if l.strip()]
    
    if not lines1 or not lines2:
        return 0.0, {}
    
    # 정확 매칭
    matches = sum(1 for l1, l2 in zip(lines1, lines2) if l1 == l2)
    total = max(len(lines1), len(lines2))
    
    return matches / total, {
        "matches": matches,
        "total": total,
        "lines1": len(lines1),
        "lines2": len(lines2)
    }


def test_bot():
    """테스트"""
    bot = LineBreakBot(use_llm=True)  # LLM 사용
    
    original_path = "/Users/subinggrae/.openclaw/media/inbound/f3432559-7ad8-4316-801c-889b9258014c.txt"
    sample_path = "/Users/subinggrae/.openclaw/media/inbound/17d6d096-6756-460b-924a-f66f35485058.txt"
    
    with open(original_path, 'r', encoding='utf-8') as f:
        original = f.read()
    
    with open(sample_path, 'r', encoding='utf-8') as f:
        sample = f.read()
    
    print("=" * 60)
    print("줄바꿈 봇 테스트 (LLM 기반)")
    print("=" * 60)
    
    # 처리
    print("\n[1] LLM 처리 중...")
    processed = bot.process(original)
    
    # 일치율
    rate, info = calculate_similarity(processed, sample)
    
    print(f"\n📊 정확 일치율: {rate * 100:.2f}%")
    print(f"   매칭: {info['matches']}/{info['total']}")
    
    # 저장
    with open("/tmp/line_break_output.txt", 'w', encoding='utf-8') as f:
        f.write(processed)
    
    # 비교
    p_lines = [l for l in processed.split('\n') if l.strip()]
    s_lines = [l for l in sample.split('\n') if l.strip()]
    
    print("\n" + "=" * 60)
    print("상세 비교")
    print("=" * 60)
    
    for i in range(min(25, len(p_lines), len(s_lines))):
        p, s = p_lines[i], s_lines[i]
        match = "✓" if p == s else "✗"
        print(f"{match} [{i+1:2d}]")
        if p != s:
            print(f"    G: {p}")
            print(f"    S: {s}")
    
    return rate


if __name__ == "__main__":
    test_bot()
