"""
Script Generator - 리포트 변환 믹스인

리포트 파싱, 대본 변환 등 리포트 기반 메서드를 제공합니다.
"""

import re
import logging

log = logging.getLogger(__name__)


class ScriptReportMixin:
    """리포트 파싱 및 대본 변환 메서드 모음.

    ScriptGenerator에 믹스인으로 사용됩니다.
    self.reports_dir, self.templates_dir (Path)가 설정되어 있어야 합니다.
    """

    # ── 리포트 기반 대본 변환 ──────────────────────────────

    def convert_report_to_script(
        self,
        report_id: str,
        content_type: str = "thesis"
    ) -> str:
        """
        리포트를 대본으로 변환

        Args:
            report_id: 리포트 ID (예: "26001")
            content_type: 콘텐츠 타입 ("thesis", "insight", "value_chain" 등)

        Returns:
            변환된 대본 문자열

        Raises:
            FileNotFoundError: 리포트 파일을 찾을 수 없음
        """
        # 리포트 로드
        report_path = self.reports_dir / f"{report_id}.md"
        if not report_path.exists():
            raise FileNotFoundError(f"리포트를 찾을 수 없습니다: {report_path}")

        with open(report_path, 'r', encoding='utf-8') as f:
            report_content = f.read()

        # 리포트 파싱
        parsed = self._parse_report(report_content)

        # 템플릿 로드
        template = self._load_template(content_type)

        # 대본 생성
        script = self._generate_script(parsed, template, content_type)

        return script

    def _parse_report(self, content: str) -> dict:
        """
        리포트 마크다운을 파싱하여 구조화

        Returns:
            {
                'title': str,
                'subtitle': str,
                'summary': str,
                'sections': [{title: str, content: str}, ...]
            }
        """
        result = {
            'title': '',
            'subtitle': '',
            'summary': '',
            'sections': []
        }

        lines = content.split('\n')

        # 제목 추출 (첫 번째 # 헤더)
        for i, line in enumerate(lines):
            if line.startswith('# '):
                result['title'] = line[2:].strip()
                # 다음 ## 헤더가 부제목
                for j in range(i+1, min(i+10, len(lines))):
                    if lines[j].startswith('## '):
                        result['subtitle'] = lines[j][3:].strip()
                        break
                break

        # 한 줄 요약 추출
        summary_match = re.search(r'## 📌 한 줄 요약\s*\n\n\*\*(.+?)\*\*', content, re.DOTALL)
        if summary_match:
            result['summary'] = summary_match.group(1).strip()

        # 섹션 추출 (## 헤더 기준)
        section_pattern = r'## ([^\n]+)\n\n(.+?)(?=\n## |\Z)'
        sections = re.findall(section_pattern, content, re.DOTALL)

        for title, content_text in sections:
            # 불필요한 섹션 제외 (한 줄 요약 등)
            if '한 줄 요약' in title or '---' in title:
                continue

            result['sections'].append({
                'title': title.strip(),
                'content': content_text.strip()
            })

        return result

    def _load_template(self, content_type: str) -> str:
        """템플릿 로드"""
        template_path = self.templates_dir / f"{content_type}.txt"

        if not template_path.exists():
            # 기본 템플릿 사용
            template_path = self.templates_dir / "thesis.txt"

        if not template_path.exists():
            # 템플릿이 없으면 기본 구조 반환
            return self._get_default_template()

        with open(template_path, 'r', encoding='utf-8') as f:
            return f.read()

    def _get_default_template(self) -> str:
        """기본 템플릿"""
        return """[인트로]
부관입니다. 초월체로부터 {topic} 정보가 도착했습니다.
오늘은 {topic}의 투자 테시스를 분석해드리겠습니다.

[후킹]
{hook}

[본론]
{body}

[결론]
{conclusion}

[아웃트로]
사령관님, 다음 보고까지 건승하십시오."""

    def _generate_script(self, parsed: dict, template: str, content_type: str) -> str:
        """파싱된 데이터와 템플릿으로 대본 생성"""

        # 주제 추출 (부제목에서 종목명이나 핵심 키워드)
        topic = parsed['subtitle'] if parsed['subtitle'] else parsed['title']

        # 후킹 문장 (요약에서 첫 1~2문장)
        hook = self._extract_hook(parsed['summary'])

        # 본론 구성
        body = self._compose_body(parsed['sections'])

        # 결론
        conclusion = self._extract_conclusion(parsed['summary'])

        # 템플릿 변수 치환
        script = template.replace('{topic}', topic)
        script = script.replace('{hook}', hook)
        script = script.replace('{body}', body)
        script = script.replace('{conclusion}', conclusion)

        return script

    def _extract_hook(self, summary: str) -> str:
        """요약에서 후킹 문장 추출 (첫 1~2문장)"""
        if not summary:
            return "이번 테시스의 핵심을 분석해드리겠습니다."

        # 첫 1~2문장 추출
        sentences = re.split(r'[.!?]\s+', summary)
        if len(sentences) >= 2:
            return '. '.join(sentences[:2]) + '.'
        return summary

    def _compose_body(self, sections: list) -> str:
        """섹션들을 본론으로 구성"""
        if not sections:
            return "상세 분석 내용이 준비 중입니다."

        body_parts = []

        # 섹션 매핑 (처음 몇 개만 사용)
        section_labels = ['1', '2', '3', '4', '5']

        for i, section in enumerate(sections[:5]):  # 최대 5개 섹션
            label = section_labels[i] if i < len(section_labels) else str(i+1)

            # 섹션 내용 정리
            content = self._convert_to_speech(section['content'])

            body_parts.append(f"{label}. {section['title']}\n{content}")

        return '\n\n'.join(body_parts)

    def _convert_to_speech(self, text: str) -> str:
        """텍스트를 말하기 좋은 형태로 변환"""

        # 1. 너무 긴 문장 분리 (100자 이상)
        sentences = re.split(r'([.!?]\s+)', text)
        result = []

        for i in range(0, len(sentences), 2):
            sentence = sentences[i]
            delimiter = sentences[i+1] if i+1 < len(sentences) else ''

            if len(sentence) > 100:
                # 쉼표나 접속사로 분리
                parts = re.split(r'(, | 그리고 | 또한 | 따라서 | 하지만 )', sentence)
                if len(parts) > 1:
                    sentence = ''.join(parts[:3]) + '. ' + ''.join(parts[3:])

            result.append(sentence + delimiter)

        text = ''.join(result)

        # 2. 불필요한 마크다운 제거
        text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)  # **볼드** -> 볼드
        text = re.sub(r'\*([^*]+)\*', r'\1', text)  # *이탤릭* -> 이탤릭
        text = re.sub(r'`([^`]+)`', r'\1', text)  # `코드` -> 코드

        # 3. 불릿 포인트 -> 자연스러운 나열
        text = re.sub(r'^\- ', '• ', text, flags=re.MULTILINE)

        return text.strip()

    def _extract_conclusion(self, summary: str) -> str:
        """요약에서 결론 부분 추출"""
        if not summary:
            return "이상으로 분석을 마칩니다."

        # 마지막 1~2문장
        sentences = re.split(r'[.!?]\s+', summary)
        if len(sentences) >= 2:
            return '. '.join(sentences[-2:]) + '.'
        return summary
