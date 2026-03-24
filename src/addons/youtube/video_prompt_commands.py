"""
비디오 프롬프트 명령어 처리 믹스인
- Discord 명령어 파싱 (parse_command)
- 명령어 핸들링 (handle_command)
"""

import re
from typing import Dict


class VideoPromptCommandsMixin:
    """명령어 처리 믹스인 — CharacterVideoPromptGenerator에서 상속"""

    # -- 속성 힌트 (실제 초기화는 메인 클래스에서) --
    current_project: dict
    _last_output_path: str

    def parse_command(self, text: str) -> Dict:
        """
        Discord 명령어 파싱
        Returns: {"command": "...", "args": [...]}
        """
        text = text.strip()

        # $캐릭터추가 @프로젝트 캐릭터명
        if text.startswith("$캐릭터추가"):
            match = re.match(r'\$캐릭터추가\s+@?(\S+)\s+@?(\S+)', text)
            if match:
                return {
                    "command": "add_character",
                    "project_name": match.group(1),
                    "character_name": match.group(2),
                }

        # $캐릭터삭제 @프로젝트 캐릭터명
        elif text.startswith("$캐릭터삭제"):
            match = re.match(r'\$캐릭터삭제\s+@?(\S+)\s+@?(\S+)', text)
            if match:
                return {
                    "command": "delete_character",
                    "project_name": match.group(1),
                    "character_name": match.group(2),
                }

        # $오브젝트추가 @프로젝트 @오브젝트명 [설명]
        elif text.startswith("$오브젝트추가"):
            match = re.match(r'\$오브젝트추가\s+@?(\S+)\s+@?(\S+)\s+(.+)', text, re.DOTALL)
            if match:
                return {
                    "command": "add_object",
                    "project_name": match.group(1),
                    "object_name": match.group(2),
                    "description": match.group(3),
                }

        # $오브젝트삭제 @프로젝트 오브젝트명
        elif text.startswith("$오브젝트삭제"):
            match = re.match(r'\$오브젝트삭제\s+@?(\S+)\s+@?(\S+)', text)
            if match:
                return {
                    "command": "delete_object",
                    "project_name": match.group(1),
                    "object_name": match.group(2),
                }

        # $프롬프트화 @프로젝트 @캐릭터 대본
        elif text.startswith("$프롬프트화"):
            match = re.match(r'\$프롬프트화\s+@?(\S+)\s+@?(\S+)\s+(.+)', text, re.DOTALL)
            if match:
                return {
                    "command": "generate_prompt",
                    "project_name": match.group(1),
                    "character_name": match.group(2),
                    "script": match.group(3),
                    "file_path": None,
                }
            # 파일 경로만 있는 경우 (추후 Discord 첨부 파일 지원)
            match = re.match(r'\$프롬프트화\s+@?(\S+)\s+@?(\S+)\s+\[파일:\s*(.+)\]', text)
            if match:
                return {
                    "command": "generate_prompt",
                    "project_name": match.group(1),
                    "character_name": match.group(2),
                    "script": "",
                    "file_path": match.group(3),
                }

        # $캐릭터목록 @프로젝트
        elif text.startswith("$캐릭터목록"):
            match = re.match(r'\$캐릭터목록\s+@?(\S+)', text)
            if match:
                return {
                    "command": "list_characters",
                    "project_name": match.group(1),
                }

        # $오브젝트목록 @프로젝트
        elif text.startswith("$오브젝트목록"):
            match = re.match(r'\$오브젝트목록\s+@?(\S+)', text)
            if match:
                return {
                    "command": "list_objects",
                    "project_name": match.group(1),
                }

        return {"command": "unknown", "text": text}

    def handle_command(self, text: str) -> str:
        """명령어 처리 및 응답 반환"""
        parsed = self.parse_command(text)

        if parsed["command"] == "add_character":
            return self.add_character(parsed["project_name"], parsed["character_name"])

        elif parsed["command"] == "delete_character":
            return self.delete_character(parsed["project_name"], parsed["character_name"])

        elif parsed["command"] == "add_object":
            return self.add_object(
                parsed["project_name"],
                parsed["object_name"],
                parsed["description"],
            )

        elif parsed["command"] == "delete_object":
            return self.delete_object(parsed["project_name"], parsed["object_name"])

        elif parsed["command"] == "generate_prompt":
            script = parsed["script"]
            file_path = parsed.get("file_path")

            # 파일에서 읽기
            if file_path:
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        script = f.read()
                except Exception as e:
                    return f"⚠️ 파일 읽기 실패: {e}"

            self.generate_prompt(
                parsed["project_name"],
                parsed["character_name"],
                script,
            )
            # 결과를 파일로만 전송
            if hasattr(self, '_last_output_path') and self._last_output_path:
                return (
                    f"✅ 프롬프트 생성 완료 ({len(self.split_into_segments(script))}개 분절)\n"
                    f"[[FILE:{self._last_output_path}]]"
                )
            return "⚠️ 프롬프트 파일 생성에 실패했습니다."

        elif parsed["command"] == "list_characters":
            self.set_project(parsed["project_name"])
            if not self.current_project["characters"]:
                return f"📝 등록된 캐릭터가 없습니다. (프로젝트: @{self.current_project['name']})"

            lines = [f"📝 **등록된 캐릭터 목록** (프로젝트: @{self.current_project['name']})\n"]
            for name, char in self.current_project["characters"].items():
                lines.append(f"- @{name}")

            return "\n".join(lines)

        elif parsed["command"] == "list_objects":
            self.set_project(parsed["project_name"])
            if not self.current_project["objects"]:
                return f"📦 등록된 오브젝트가 없습니다. (프로젝트: @{self.current_project['name']})"

            lines = [f"📦 **등록된 오브젝트 목록** (프로젝트: @{self.current_project['name']})\n"]
            for name, obj in self.current_project["objects"].items():
                desc = obj.get("description", "")
                lines.append(f"- @{name}: {desc}")

            return "\n".join(lines)

        else:
            return (
                "⚠️ 알 수 없는 명령어입니다.\n"
                "사용 가능한 명령어:\n"
                "- $캐릭터추가 @프로젝트 캐릭터명\n"
                "- $캐릭터삭제 @프로젝트 캐릭터명\n"
                "- $오브젝트추가 @프로젝트 @오브젝트명 [설명]\n"
                "- $오브젝트삭제 @프로젝트 오브젝트명\n"
                "- $프롬프트화 @프로젝트 @캐릭터 [텍스트]\n"
                "- $캐릭터목록 @프로젝트\n"
                "- $오브젝트목록 @프로젝트"
            )
