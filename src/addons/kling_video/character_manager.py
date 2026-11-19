"""
캐릭터 DB 관리
video_characters.json 로드/저장/추가
"""

import os
import json
import time
from typing import Dict

CHARACTERS_DB_PATH = "/Volumes/Core/Vault/hivemind/💻 Projects/Project Overmind/db/video_characters.json"


class CharacterManager:
    def __init__(self, db_path: str = CHARACTERS_DB_PATH):
        self.db_path = db_path
        self.characters = self._load()

    def _load(self) -> Dict:
        """캐릭터 DB 로드"""
        if os.path.exists(self.db_path):
            try:
                with open(self.db_path, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save(self):
        """캐릭터 DB 저장"""
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        with open(self.db_path, 'w', encoding='utf-8') as f:
            json.dump(self.characters, f, ensure_ascii=False, indent=2)

    def get_all(self) -> Dict:
        """전체 캐릭터 반환"""
        return self.characters

    def add(self, name: str, description: str = None, role: str = None) -> bool:
        """캐릭터 추가"""
        if not description:
            color_map = {
                "빨강": "crimson red",
                "파랑": "azure blue",
                "초록": "emerald green",
                "노랑": "golden yellow",
                "보라": "royal purple",
                "검정": "obsidian black",
                "흰색": "pearl white"
            }

            color = None
            for kr, en in color_map.items():
                if kr in name:
                    color = en
                    break

            if not color:
                color = "standard"

            if "마린" in name:
                description = f"{color} Terran Marine in power armor with glowing visor"
                role = "frontline combat unit"
            else:
                description = f"{color} character"
                role = "generic character"

        self.characters[name] = {
            "description": description,
            "role": role,
            "created_at": int(time.time())
        }

        self._save()
        return True
