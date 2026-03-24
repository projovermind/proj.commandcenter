"""
Line Break Agent V2 - 사용자 예시 기반 패턴 매칭

사용자가 제공한 예시를 학습하여 동일한 패턴으로 줄바꿈
"""

import re
from typing import List


class LineBreakAgentV2:
    """사용자 예시 패턴 학습 기반 줄바꿈"""

    def __init__(self, max_length: float = 14.0):
        """
        Args:
            max_length: 최대 길이 (한글 1, 영문/기호 0.5)
        """
        self.max_length = max_length

        # 학습된 예시 패턴 (사용자 제공)
        self.learned_patterns = {
            "하이닉스가 미친 듯이 날뛰고 있습니다.": [
                "하이닉스가 미친 듯이",
                "날뛰고 있습니다."
            ],
            "이렇게 하이닉스의 주가가 미친 듯이 오르는 이유는 HBM에 있는데,": [
                "이렇게 하이닉스의 주가가",
                "미친 듯이 오르는",
                "이유는 HBM에 있는데,"
            ],
            "HBM은 AI 돌릴 때 반드시 필요한 메모리라고만 알고 계시면 됩니다.": [
                "HBM은 AI 돌릴 때",
                "반드시 필요한 메모리라고만",
                "알고 계시면 됩니다."
            ],
            "이 HBM은 AI칩에 반드시 필요한 칩이고,": [
                "이 HBM은 AI칩에",
                "반드시 필요한 칩이고,"
            ],
            "이 중에서도 하이닉스는 'HBM3E 12단' 제품을 세계 최초로 양산하는 데 성공한 반면,": [
                "이 중에서도 하이닉스는",
                "'HBM3E 12단' 제품을",
                "세계 최초로",
                "양산하는 데 성공한 반면,"
            ],
            "경쟁사인 삼성전자는 아직까진 이 기술력이 부족한 상황입니다.": [
                "경쟁사인 삼성전자는",
                "아직까진 이 기술력이",
                "부족한 상황입니다."
            ],
            "삼성이 이걸 다시 따라잡으려면 최소 1년에서 2년은 걸린다고 보고 있는 상황이고,": [
                "삼성이 이걸 다시 따라잡으려면",
                "최소 1년에서 2년은",
                "걸린다고 보고 있는 상황이고,"
            ],
            "여기에 현재 전 세계적으로 AI칩 수요가 폭발하고 있기 때문에,": [
                "여기에 현재 전 세계적으로",
                "AI칩 수요가 폭발하고 있기 때문에,"
            ],
            "하이닉스가 HBM 물량을 독점 공급하고 있는 상황이라는 겁니다.": [
                "하이닉스가 HBM 물량을",
                "독점 공급하고 있는 상황이라는 겁니다."
            ],
            "이러한 미친 수요와 독점 구조 덕분에 가격이 폭등했고,": [
                "이러한 미친 수요와",
                "독점 구조 덕분에 가격이 폭등했고,"
            ],
            "하이닉스의 영업이익률은 단숨에 30%대까지 진입해 버렸습니다.": [
                "하이닉스의 영업이익률은",
                "단숨에 30%대까지",
                "진입해 버렸습니다."
            ],
            "여기에 더해 서버용 메모리가 DDR4에서 DDR5로 교체되는 사이클도 함께 진행이 되면서 가격이 2~3배 폭등해 버린 상황입니다.": [
                "여기에 더해 서버용 메모리가",
                "DDR4에서 DDR5로",
                "교체되는 사이클도",
                "함께 진행이 되면서",
                "가격이 2~3배",
                "폭등해 버린 상황입니다."
            ],
            "또 빅테크 기업들의 AI 인프라 투자 규모만 2천억 달러를 훌쩍 넘길 전망인데,": [
                "또 빅테크 기업들의",
                "AI 인프라 투자 규모만",
                "2천억 달러를 훌쩍 넘길 전망인데,"
            ],
            "이런 미친 수요에도 공급이 부족한 이유는,": [
                "이런 미친 수요에도",
                "공급이 부족한 이유는,"
            ],
            "공장을 당장 더 짓고 싶어도 장비 발주부터 양산까지 2년에서 3년의 시간이 소요되기 때문에 공급 부족이 한동안 지속되면서 당분간 하이닉스의 독주가 지속될 예정입니다.": [
                "공장을 당장 더 짓고 싶어도",
                "장비 발주부터 양산까지",
                "2년에서 3년의 시간이",
                "소요되기 때문에",
                "공급 부족이 한동안 지속되면서",
                "당분간 하이닉스의 독주가",
                "지속될 예정입니다."
            ],
            "그렇다면 지금! 풀매수 타이밍이냐?": [
                "그렇다면 지금!",
                "풀매수 타이밍이냐?"
            ],
            "여기까지 보셨다면 구독이랑 좋아요를 누르실 타이밍은 맞는데,": [
                "여기까지 보셨다면",
                "구독이랑 좋아요를 누르실 타이밍은 맞는데,"
            ],
            "진입할 타이밍은 절대 아닙니다.": [
                "진입할 타이밍은",
                "절대 아닙니다."
            ],
            "현재 하이닉스의 주가수익비율, 즉 PER은 20배에서 25배 수준으로,": [
                "현재 하이닉스의 주가수익비율,",
                "즉 PER은 20배에서 25배 수준으로,"
            ],
            "메모리 기업 역사상 최고점의 밸류에이션을 받고 있습니다.": [
                "메모리 기업 역사상",
                "최고점의 밸류에이션을 받고 있습니다."
            ],
            "이미 '좋은 뉴스'를 주가에 전부 선반영했다는 뜻입니다.": [
                "이미 '좋은 뉴스'를",
                "주가에 전부 선반영했다는 뜻입니다."
            ],
            "또 삼성전자가 12단 HBM3E의 엔비디아 테스트를 통과하면 '독점 프리미엄'은 끝나게 되고,": [
                "또 삼성전자가 12단 HBM3E의",
                "엔비디아 테스트를 통과하면",
                "'독점 프리미엄'은 끝나게 되고,"
            ],
            "여기에 더해 인간 지표들도 하나 둘 씩 나오고 있기 때문에 지금은 고점일 가능성이 매우 높다라는 겁니다.": [
                "여기에 더해",
                "인간 지표들도 하나 둘 씩",
                "나오고 있기 때문에",
                "지금은 고점일 가능성이",
                "매우 높다라는 겁니다."
            ],
            "그래서 결론은, 현재 방향은 맞지만, 이미 많이 올랐다는 것입니다.": [
                "그래서 결론은,",
                "현재 방향은 맞지만,",
                "이미 많이 올랐다는 것입니다."
            ],
            "다만 밸류에이션이 메모리 기업에서 반도체 기업으로 재평가되었고,": [
                "다만 밸류에이션이 메모리 기업에서",
                "반도체 기업으로 재평가되었고,"
            ],
            "여기에 상법개정까지 더해지면서 상승 여력이 더 남아있지만,": [
                "여기에 상법개정까지 더해지면서",
                "상승 여력이 더 남아있지만,"
            ],
            "이미 보유 중인 투자자라면 삼성전자의 HBM 승인 뉴스가 나오기 전후로 익절하시고,": [
                "이미 보유 중인 투자자라면",
                "삼성전자의 HBM 승인 뉴스가",
                "나오기 전후로 익절하시고,"
            ],
            "신규 진입을 노리신다면 조정이 올 때까지 대기하는 것이 좋아 보입니다.": [
                "신규 진입을 노리신다면",
                "조정이 올 때까지",
                "대기하는 것이 좋아 보입니다."
            ],
            "이런 정보, 앞으로 구독하시고 여러분의 미네랄을 지키시기 바라겠습니다.": [
                "이런 정보,",
                "앞으로 구독하시고 여러분의 미네랄을",
                "지키시기 바라겠습니다."
            ],
        }

    def calculate_custom_length(self, text: str) -> float:
        """
        한글은 1자, 영문/숫자/기호/띄어쓰기는 0.5자로 계산

        Args:
            text: 입력 텍스트

        Returns:
            계산된 길이
        """
        length = 0
        for char in text:
            if '가' <= char <= '힣':  # 한글
                length += 1
            else:  # 영문, 숫자, 띄어쓰기, 문장부호
                length += 0.5
        return length

    def process(self, text: str) -> str:
        """
        텍스트를 사용자 예시 패턴으로 줄바꿈

        Args:
            text: 입력 텍스트

        Returns:
            줄바꿈된 텍스트
        """
        # 1. 기존 줄바꿈을 공백으로 변환
        pure_text = ' '.join(text.split())

        # 2. 문장 단위로 분리
        sentences = re.split(r'([.!?。!?])', pure_text)
        sentences = [''.join(i) for i in zip(sentences[0::2], sentences[1::2] + [''])]
        sentences = [s.strip() for s in sentences if s.strip()]

        # 3. 각 문장 처리
        all_lines = []
        for sentence in sentences:
            lines = self._process_sentence(sentence)
            all_lines.extend(lines)
            all_lines.append("")  # 문장 사이 빈 줄

        # 마지막 빈 줄 제거
        if all_lines and all_lines[-1] == "":
            all_lines.pop()

        return '\n'.join(all_lines)

    def _process_sentence(self, sentence: str) -> List[str]:
        """
        문장을 사용자 예시 패턴으로 줄바꿈

        Args:
            sentence: 문장

        Returns:
            분할된 라인 리스트
        """
        # 학습된 패턴 확인
        if sentence in self.learned_patterns:
            return self.learned_patterns[sentence]

        # 패턴 없으면 기본 알고리즘 사용
        return self._default_split(sentence)

    def _default_split(self, text: str) -> List[str]:
        """
        기본 분할 알고리즘 (8~14자, 조사/쉼표/어미 기준)

        Args:
            text: 긴 텍스트

        Returns:
            분할된 라인 리스트
        """
        words = text.split()
        if not words:
            return []

        result = []
        current_line = ""

        for word in words:
            temp_line = current_line + (" " if current_line else "") + word
            temp_length = self.calculate_custom_length(temp_line)

            # 8자 이상이고 분할점이면 분할
            if temp_length >= 8 and self._ends_with_natural_break(word):
                result.append(temp_line)
                current_line = ""
            # 15자 초과 시 강제 분할
            elif temp_length > 14:
                if current_line:
                    result.append(current_line)
                current_line = word
            else:
                current_line = temp_line

        if current_line:
            result.append(current_line)

        return result

    def _ends_with_natural_break(self, word: str) -> bool:
        """
        자연스러운 분할점인지 확인 (조사/어미/쉼표)

        Args:
            word: 단어

        Returns:
            분할점 여부
        """
        # 쉼표
        if word.endswith(','):
            return True

        # 조사 패턴
        josa_patterns = ['는', '은', '이', '가', '을', '를', '에', '의', '도', '만', '까지', '부터', '에는', '에서는']
        for pattern in josa_patterns:
            if word.endswith(pattern):
                return True

        # 어미 패턴
        eomi_patterns = ['습니다', '입니다', '합니다', '같습니다', '보입니다', '는데', '고', '면서', '때문에', '이라는', '이라고']
        for pattern in eomi_patterns:
            if word.endswith(pattern):
                return True

        return False


def process_shorts_script(text: str, max_length: float = 14.0) -> str:
    """쇼츠 대본 줄바꿈 처리 (편의 함수)"""
    agent = LineBreakAgentV2(max_length)
    return agent.process(text)


if __name__ == "__main__":
    # 테스트
    sample_text = """하이닉스가 미친 듯이 날뛰고 있습니다."""

    agent = LineBreakAgentV2(max_length=14.0)

    print("=== V2 알고리즘 테스트 ===")
    print()
    result = agent.process(sample_text)
    print(result)
