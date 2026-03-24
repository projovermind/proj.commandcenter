"""
Linebreak Agent - 유튜브 자막용 줄바꿈 에이전트

쇼츠용 자막 텍스트를 20자 이하로 줄바꿈합니다.
"""

import re
from typing import List


class LinebreakAgent:
    """유튜브 자막용 줄바꿈 에이전트"""

    def __init__(self, max_length: int = 20):
        """
        Args:
            max_length: 최대 길이 (기본 20자)
        """
        self.max_length = max_length

    def calculate_length(self, text: str) -> float:
        """
        텍스트 길이 계산

        한글 = 1자
        영어/숫자/공백/점 = 0.5자
        """
        length = 0.0
        for char in text:
            if '가' <= char <= '힣':
                length += 1.0
            else:
                length += 0.5
        return length

    def process_text(self, text: str) -> str:
        """
        텍스트 처리
        
        로직:
        1. 문장을 공백으로 단어 분리
        2. 단어 추가하면서 20자 이하인지 확인
        3. 20자 초과하면 줄바꿈
        """
        if not text or not text.strip():
            return text

        # 문장 단위 분리 (마침표, 느낌표, 물음표)
        sentences = re.split(r'([.!?]\s*)', text)
        
        # 구두점 다시 붙이기
        merged = []
        for i in range(0, len(sentences) - 1, 2):
            if i + 1 < len(sentences):
                merged.append(sentences[i] + sentences[i + 1])
            else:
                merged.append(sentences[i])
        if len(sentences) % 2 == 1 and sentences[-1].strip():
            merged.append(sentences[-1])

        result_lines = []
        
        for sentence in merged:
            sentence = sentence.strip()
            if not sentence:
                continue
            
            # 단어 분리 (공백 기준)
            words = sentence.split()
            
            current_line = ""
            for word in words:
                # 현재 줄에 단어 추가했을 때 길이 계산
                test_line = current_line + (" " if current_line else "") + word
                test_length = self.calculate_length(test_line)
                
                if test_length <= self.max_length:
                    # 20자 이하면 추가
                    current_line = test_line
                else:
                    # 20자 초과면 줄바꿈
                    if current_line:
                        result_lines.append(current_line)
                    current_line = word
            
            # 마지막 줄 추가
            if current_line:
                result_lines.append(current_line)

        return '\n'.join(result_lines)

    def save_to_file(self, text: str, output_path: str):
        """TXT 파일로 저장"""
        from pathlib import Path
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(text)
        
        print(f"✅ 저장 완료: {output_path}")
