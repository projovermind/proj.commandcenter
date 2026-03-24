"""
Script Generator - 쇼츠 대본 생성 믹스인

쇼츠용 대본 생성, 콩글리시 변환 등 쇼츠 전용 메서드를 제공합니다.
"""

import re
import logging

from addons.youtube._script_prompts import KONGLISH_MAP, KONGLISH_TRANSLATE_MAP

log = logging.getLogger(__name__)


class ScriptShortsMixin:
    """쇼츠 대본 생성 메서드 모음.

    ScriptGenerator에 믹스인으로 사용됩니다.
    self.reports_dir (Path)가 설정되어 있어야 합니다.
    _parse_report() 메서드가 필요합니다 (ScriptReportMixin 제공).
    """

    def convert_to_konglish(self, text: str) -> str:
        """한국어 -> 콩글리시 변환 (쇼츠용)"""
        result = text
        for kr, en in KONGLISH_MAP.items():
            result = result.replace(kr, en)
        return result

    def generate_shorts_script(
        self,
        report_id: str,
        style: str = "konglish"
    ) -> str:
        """
        쇼츠용 대본 생성 (30~60초) - 코딩애플 스타일
        구조: Not enough minerals -> 결론 먼저 -> 풀이

        Args:
            report_id: 리포트 ID
            style: "konglish" (콩글리시) 또는 "normal"

        Returns:
            쇼츠용 대본 (한국어 + 영어 자막)
        """
        # 리포트 로드
        report_path = self.reports_dir / f"{report_id}.md"
        if not report_path.exists():
            raise FileNotFoundError(f"리포트를 찾을 수 없습니다: {report_path}")

        with open(report_path, 'r', encoding='utf-8') as f:
            report_content = f.read()

        # 파싱
        parsed = self._parse_report(report_content)

        # 코딩애플 스타일: 결론 먼저
        conclusion_kr = self._extract_shorts_conclusion_first(parsed['summary'])

        # 풀이 (쉽고 재미있게)
        explanation_kr = self._extract_shorts_explanation(parsed['sections'])

        if style == "konglish":
            # 콩글리시 버전 (나중에 확장)
            conclusion_en = self._translate_to_konglish(conclusion_kr)
            explanation_en = self._translate_to_konglish(explanation_kr)

            return f"Not enough minerals.\n\n{conclusion_kr}\n{conclusion_en}\n\n{explanation_kr}\n{explanation_en}"
        else:
            # 일반 버전
            return f"Not enough minerals.\n\n{conclusion_kr}\n\n{explanation_kr}"

    def _extract_shorts_conclusion_first(self, summary: str) -> str:
        """결론 먼저 (코딩애플 스타일) - 핵심 한 문장"""
        if not summary:
            return "결론부터 말하면 이게 중요합니다."

        # 핵심 키워드 추출
        # 예: "BTC $120K+ 목표" -> "비트코인 12만달러 간다"
        conclusion = summary

        # 화살표 -> 제거하고 간결하게
        if '→' in conclusion:
            conclusion = conclusion.split('→')[-1].strip()

        # 50자 제한
        if len(conclusion) > 50:
            # 문장 끝에서 자르기
            conclusion = conclusion[:50].rsplit(' ', 1)[0] + '...'

        return conclusion

    def _extract_shorts_explanation(self, sections: list) -> str:
        """풀이 (쉽고 재미있게) - 2~3문장, 150자 이내"""
        if not sections:
            return "왜 그렇게 되는지 알아볼까요? 자세한 건 리포트를 참고하세요."

        explanations = []
        total_len = 0

        for section in sections[:3]:  # 최대 3개 섹션
            title = section['title']
            content = section['content']

            # 섹션 제목을 자연스러운 연결어로 변환
            if '지금 무슨 일' in title:
                prefix = "일단 상황부터 볼게요."
            elif '인과 체인' in title or '단계' in title:
                prefix = "왜 그렇게 되냐면요."
            elif '역사적 선례' in title:
                prefix = "과거에도 이런 적 있어요."
            elif '리스크' in title:
                prefix = "근데 조심할 점도 있어요."
            else:
                prefix = ""

            # 핵심 내용 1문장만 추출
            content_clean = re.sub(r'[#*`]', '', content)  # 마크다운 제거
            content_clean = re.sub(r'\n+', ' ', content_clean)  # 줄바꿈 제거
            content_clean = re.sub(r'\s+', ' ', content_clean)  # 다중 공백 제거

            # 서브헤더 제거
            content_clean = re.sub(r'[^.!?]{0,30}[:：]\s*', '', content_clean)
            # 대괄호/소괄호 제거
            content_clean = re.sub(r'[【\[].*?[\]】]', '', content_clean)
            content_clean = re.sub(r'\([^)]*\)', '', content_clean)

            sentences = re.split(r'[.!?]\s+', content_clean)

            # 의미 있는 문장만 선택 (20자 이상, 불릿 제외)
            valid_sentences = [s for s in sentences if len(s) > 20 and not s.startswith('•')]

            if valid_sentences:
                # 첫 문장만 사용
                sentence = valid_sentences[0]

                # 60자 제한
                if len(sentence) > 60:
                    sentence = sentence[:60] + '...'

                # 전체 길이 체크
                if total_len + len(prefix) + len(sentence) > 150:
                    break

                if prefix:
                    explanations.append(f"{prefix} {sentence}")
                else:
                    explanations.append(sentence)

                total_len += len(prefix) + len(sentence)

        return ' '.join(explanations) if explanations else "상세 분석은 리포트를 참고하세요."

    def _translate_to_konglish(self, text: str) -> str:
        """콩글리시 변환 (기본 버전)"""
        result = text
        for kr, en in KONGLISH_TRANSLATE_MAP.items():
            result = result.replace(kr, en)
        return result
