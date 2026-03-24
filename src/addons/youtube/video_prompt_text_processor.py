"""
비디오 프롬프트 텍스트 처리 믹스인
- 텍스트 분절 (split_into_segments)
- LLM 기반 의미 그룹핑 (_llm_group_by_meaning)
- 인물 감지 및 매핑 (_extract_person_mapping)
- 고유명사 치환 (_sanitize_with_mapping, _sanitize_proper_nouns)
"""

import json
import re
from typing import Dict, List


class VideoPromptTextProcessor:
    """텍스트 처리 믹스인 — CharacterVideoPromptGenerator에서 상속"""

    # -- 속성 힌트 (실제 초기화는 메인 클래스에서) --
    use_llm: bool
    call_llm: object
    llm_model: object
    current_project: dict

    # ── 분절 ──────────────────────────────────────────

    def split_into_segments(self, text: str, use_llm: bool = False) -> List[str]:
        """
        텍스트를 의미 단위로 분절
        더 세분화된 분절: 문장 단위 + 접속사 기준 분리
        """
        # 1차: 빈 줄 기준 분리
        initial_segments = re.split(r'\n\s*\n|\n\n', text.strip())

        # 각 분절 정리
        cleaned_segments = []
        for seg in initial_segments:
            seg = seg.strip()
            if seg:
                cleaned_segments.append(seg)

        # 2차: 각 분절 내에서 문장 단위로 분리 + 세분화
        final_segments = []
        for segment in cleaned_segments:
            # 문장 분리 (. ! ? 기준) + 쉼표, 접속사 기준 추가 분리
            sentences = re.split(r'(?<=[.!?])\s+', segment)

            for sentence in sentences:
                sentence = sentence.strip()
                if not sentence:
                    continue

                # 추가 분리: 접속사 기준
                connectors = [
                    '여기에', '그리고', '그래서', '따라서', '하지만',
                    '그런데', '또한', '이렇게', '또', '더욱이', '아울러',
                ]

                # 접속사가 문장 중간에 있으면 분리 시도
                sub_parts = [sentence]
                for connector in connectors:
                    new_parts = []
                    for part in sub_parts:
                        # 접속사로 시작하는지 확인
                        if part.startswith(connector) and len(new_parts) > 0:
                            new_parts.append(part)
                        else:
                            # 접속사 앞에서 분리 (쉼표 + 접속사)
                            pattern = rf',\s*{connector}'
                            if re.search(pattern, part):
                                splits = re.split(rf'(,\s*{connector})', part, maxsplit=1)
                                if len(splits) > 1:
                                    new_parts.append(splits[0].strip())
                                    new_parts.append(
                                        splits[1].strip() + splits[2].strip()
                                        if len(splits) > 2
                                        else splits[1].strip()
                                    )
                                else:
                                    new_parts.append(part)
                            else:
                                new_parts.append(part)
                    sub_parts = new_parts

                final_segments.extend(sub_parts)

        return final_segments

    # ── LLM 의미 그룹핑 ──────────────────────────────

    def _llm_group_by_meaning(self, segments: List[str]) -> List[str]:
        """LLM으로 의미 단위 재그룹핑"""
        # lazy import — path setup은 메인 모듈이 담당
        from utils.prompt_loader import get_prompt, reload_prompts

        reload_prompts()
        system_prompt = get_prompt("youtube_addon", "segment_grouping_system")

        user_prompt = "Segments to group:\n" + "\n".join(
            f"{i+1}. {seg}" for i, seg in enumerate(segments)
        )

        response = self.call_llm(
            user_prompt=user_prompt,
            system=system_prompt,
            model=self.llm_model,
        )

        # 응답 파싱
        grouped = [seg.strip() for seg in response.split('|') if seg.strip()]

        return grouped if grouped else segments

    # ── 인물 감지 / 매핑 ──────────────────────────────

    def _extract_person_mapping(self, script: str, main_character: str) -> Dict[str, str]:
        """
        대본에서 실제 인물명을 감지하고 캐릭터에 자동 매핑.
        첫 번째(또는 가장 중요한) 인물 → 메인 캐릭터, 나머지 → 서브 캐릭터 순서대로 배정.
        Returns: {"일론머스크": "@빨강마린", "워런버핏": "@파랑마린", ...}
        """
        if not self.use_llm or not self.current_project:
            return {}

        system = """You are a named entity extractor. Extract ALL real person names from the given Korean text.

Rules:
- Extract ONLY real person names (CEOs, investors, politicians, celebrities, etc.)
- Do NOT extract company names, product names, or fictional characters
- Return as JSON array in order of importance/prominence in the text
- If no real person names found, return empty array []
- Output ONLY the JSON array, nothing else

Examples:
Input: "일론머스크는 여기서 대박을 터트리고 있습니다"
Output: ["일론머스크"]

Input: "워런 버핏이 매도하고 일론 머스크가 매수했습니다"
Output: ["워런 버핏", "일론 머스크"]

Input: "반도체 시장이 급등하고 있습니다"
Output: []"""

        try:
            response = self.call_llm(
                user_prompt=script,
                system=system,
                model=self.llm_model,
            )
            persons = json.loads(response.strip())
            if not isinstance(persons, list) or not persons:
                return {}
        except Exception as e:
            print(f"⚠️ 인물 감지 실패: {e}")
            return {}

        main_char_clean = main_character.replace("@", "")

        # 인물이 1명이면 → 메인 캐릭터가 그 인물 역할
        # 인물이 다수면 → 매핑 없이 메인 캐릭터가 상황을 설명/관찰하는 역할
        if len(persons) == 1:
            return {persons[0]: f"@{main_char_clean}"}
        else:
            return {}

    # ── 고유명사 치환 ─────────────────────────────────

    def _sanitize_with_mapping(self, text: str, person_mapping: Dict[str, str]) -> str:
        """
        인물명은 매핑된 캐릭터명으로, 나머지 고유명사는 일반 용어로 치환.
        """
        if not self.use_llm:
            return text

        # 매핑 정보를 치환 규칙에 포함
        person_rules = ""
        if person_mapping:
            person_rules = "\n\nPerson-to-character mapping (use EXACTLY these replacements):\n"
            for person, char in person_mapping.items():
                person_rules += f'- "{person}" → "{char}"\n'

        system = f"""You are a text preprocessor. Replace proper nouns according to the rules below.

Rules:
- Company names → generic industry descriptor (e.g., "하이닉스" → "반도체 회사", "테슬라" → "전기차 회사")
- Product names → generic product type (e.g., "HBM3E" → "최신 메모리 칩", "아이폰" → "스마트폰")
- Ticker symbols → remove or replace (e.g., "NVDA" → "AI 반도체 기업")
- Keep the sentence structure and meaning EXACTLY the same
- Keep all non-proper-noun words unchanged
- Output ONLY the replaced text, nothing else
- If there are NO proper nouns, return the text as-is{person_rules}"""

        try:
            response = self.call_llm(
                user_prompt=text,
                system=system,
                model=self.llm_model,
            )
            return response.strip()
        except Exception as e:
            print(f"⚠️ 고유명사 치환 실패, 원문 사용: {e}")
            return text

    def _sanitize_proper_nouns(self, text: str) -> str:
        """LLM을 사용하여 고유명사를 일반 용어로 치환 (매핑 없는 폴백)"""
        return self._sanitize_with_mapping(text, {})
