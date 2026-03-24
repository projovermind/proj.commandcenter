"""
대본 처리
대본 분할 (분절화) 및 프롬프트 추출
"""

import re
from typing import List


class ScriptProcessor:
    def split_script(self, script: str, max_chars: int = 10000) -> List[str]:
        """대본 분할 (줄바꿈 기준, 빈 줄 무시, 10자 미만은 다음 줄과 병합)"""
        segments = []
        pending_line = ""

        for line in script.split('\n'):
            line = line.strip()
            if not line:
                continue

            if pending_line:
                line = pending_line + " " + line
                pending_line = ""

            if len(line) < 10:
                pending_line = line
            else:
                segments.append(line)

        if pending_line:
            if segments:
                segments[-1] += " " + pending_line
            else:
                segments.append(pending_line)

        return segments

    def extract_prompts(self, script: str) -> List[str]:
        """프롬프트 포함 대본에서 프롬프트만 추출"""
        prompts = re.findall(r'\[분절\d+: ([^\]]+)\]', script)
        return prompts
