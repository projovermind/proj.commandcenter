#!/usr/bin/env python3
"""
프로젝트 기반 비디오 프롬프트 생성기
Discord 명령어: $캐릭터추가, $오브젝트추가, $프롬프트화
프로젝트 구조: @프로젝트명/캐릭터, @프로젝트명/오브젝트
"""

import json
import os
import sys
import tempfile
from typing import Dict, Optional, List
from pathlib import Path

_SRC_DIR = str(Path(__file__).resolve().parent.parent.parent)
if _SRC_DIR not in sys.path:
    sys.path.insert(0, _SRC_DIR)

import utils  # noqa: F401  -- ensures Overmind src on path
from utils.prompt_loader import get_prompt, reload_prompts

from addons.youtube.video_prompt_text_processor import VideoPromptTextProcessor
from addons.youtube.video_prompt_commands import VideoPromptCommandsMixin


class CharacterVideoPromptGenerator(VideoPromptTextProcessor, VideoPromptCommandsMixin):
    """프로젝트 기반 비디오 프롬프트 생성기"""

    def __init__(self, base_dir: str = None):
        if base_dir is None:
            base_dir = os.path.dirname(__file__)

        self.base_dir = base_dir
        self.current_project = None

        # LLM 클라이언트
        try:
            from utils.llm_client import call_llm, LLMModel
            self.call_llm = call_llm
            self.llm_model = LLMModel.FAST
            self.use_llm = True
        except Exception as e:
            print(f"LLM 클라이언트 로드 실패: {e}")
            self.use_llm = False

    def set_project(self, project_name: str):
        """프로젝트 설정"""
        project_name = project_name.replace("@", "")
        project_dir = os.path.join(self.base_dir, f"@{project_name}")

        if not os.path.exists(project_dir):
            os.makedirs(project_dir)

        # 파일 경로 정의
        characters_file = os.path.join(project_dir, "characters.json")
        objects_file = os.path.join(project_dir, "objects.json")

        # 프로젝트 정보 저장
        self.current_project = {
            "name": project_name,
            "dir": project_dir,
            "characters_file": characters_file,
            "objects_file": objects_file,
            "characters": self._load_json(characters_file, "characters"),
            "objects": self._load_json(objects_file, "objects")
        }

        return f"✅ 프로젝트 @{project_name} 로드 완료"

    def _load_json(self, filepath: str, key: str) -> Dict:
        """JSON 파일 로드"""
        try:
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                return data.get(key, {})
        except FileNotFoundError:
            # 파일 생성
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({key: {}}, f, ensure_ascii=False, indent=2)
            return {}

    def _save_json(self, filepath: str, key: str, data: Dict):
        """JSON 파일 저장"""
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump({key: data}, f, ensure_ascii=False, indent=2)

    def add_character(self, project_name: str, character_name: str):
        """
        새 캐릭터 추가
        Usage: $캐릭터추가 @프로젝트 캐릭터명
        """
        self.set_project(project_name)
        character_name = character_name.replace("@", "")

        if character_name in self.current_project["characters"]:
            return f"⚠️ @{character_name} 캐릭터가 이미 존재합니다."

        self.current_project["characters"][character_name] = {
            "name": character_name
        }

        self._save_json(self.current_project["characters_file"], "characters", self.current_project["characters"])
        return f"✅ @{character_name} 캐릭터가 추가되었습니다! (프로젝트: @{self.current_project['name']})"

    def delete_character(self, project_name: str, character_name: str):
        """
        캐릭터 삭제
        Usage: $캐릭터삭제 @프로젝트 캐릭터명
        """
        self.set_project(project_name)
        character_name = character_name.replace("@", "")

        if character_name not in self.current_project["characters"]:
            return f"⚠️ @{character_name} 캐릭터가 존재하지 않습니다."

        del self.current_project["characters"][character_name]
        self._save_json(self.current_project["characters_file"], "characters", self.current_project["characters"])
        return f"✅ @{character_name} 캐릭터가 삭제되었습니다! (프로젝트: @{self.current_project['name']})"

    def delete_object(self, project_name: str, object_name: str):
        """
        오브젝트 삭제
        Usage: $오브젝트삭제 @프로젝트 오브젝트명
        """
        self.set_project(project_name)
        object_name = object_name.replace("@", "")

        if object_name not in self.current_project["objects"]:
            return f"⚠️ @{object_name} 오브젝트가 존재하지 않습니다."

        del self.current_project["objects"][object_name]
        self._save_json(self.current_project["objects_file"], "objects", self.current_project["objects"])
        return f"✅ @{object_name} 오브젝트가 삭제되었습니다! (프로젝트: @{self.current_project['name']})"

    def add_object(self, project_name: str, object_name: str, description: str, keywords: List[str] = None):
        """
        새 오브젝트 추가
        Usage: $오브젝트추가 @프로젝트 @오브젝트명 [설명]
        """
        self.set_project(project_name)
        object_name = object_name.replace("@", "")

        if object_name in self.current_project["objects"]:
            return f"⚠️ @{object_name} 오브젝트가 이미 존재합니다."

        # 키워드 자동 추출 (선택적)
        if keywords is None:
            keywords = []

        self.current_project["objects"][object_name] = {
            "name": object_name,
            "description": description,
            "keywords": keywords
        }

        self._save_json(self.current_project["objects_file"], "objects", self.current_project["objects"])
        return f"✅ @{object_name} 오브젝트가 추가되었습니다!\n설명: {description}\n프로젝트: @{self.current_project['name']}"

    def get_character(self, name: str) -> Optional[Dict]:
        """캐릭터 정보 조회"""
        name = name.replace("@", "")
        return self.characters.get(name)

    def get_object(self, name: str) -> Optional[Dict]:
        """오브젝트 정보 조회"""
        name = name.replace("@", "")
        return self.objects.get(name)

    def generate_prompt(self, project_name: str, character_name: str, script: str) -> str:
        """
        캐릭터 + 오브젝트 기반 프롬프트 생성 (창의적 장면 연출)
        Usage: $프롬프트화 @프로젝트 @캐릭터 [텍스트]
        """
        self.set_project(project_name)

        character = self.current_project["characters"].get(character_name.replace("@", ""))

        if not character:
            return f"⚠️ @{character_name} 캐릭터를 찾을 수 없습니다. (프로젝트: @{self.current_project['name']})"

        if not self.use_llm:
            return "⚠️ LLM 클라이언트가 없습니다."

        char_name = character.get("name", "Unknown")

        # 인물 자동 감지 및 캐릭터 매핑
        person_mapping = self._extract_person_mapping(script, char_name)

        # 고유명사 치환 (매핑 기반)
        sanitized_script = self._sanitize_with_mapping(script, person_mapping)

        # 분절 나누기 (원문 + 치환본 동일 구조로 분절)
        segments = self.split_into_segments(script)
        sanitized_segments = self.split_into_segments(sanitized_script)

        if not segments:
            return "⚠️ 분절할 내용이 없습니다."

        # 분절 수 불일치 시 치환본을 원문 기준으로 맞춤
        if len(sanitized_segments) != len(segments):
            sanitized_segments = [self._sanitize_with_mapping(seg, person_mapping) for seg in segments]

        # 오브젝트 라이브러리 구성
        objects_library = ""
        if self.current_project["objects"]:
            objects_library = "\n\n[Available Objects - Use ONLY if relevant]:\n"
            for obj_name, obj_data in self.current_project["objects"].items():
                desc = obj_data.get("description", "")
                objects_library += f"- @{obj_name}: {desc}\n"
            objects_library += "\nNote: Only use objects that naturally fit. Do not force objects into unrelated scenarios."

        # 인물-캐릭터 매핑 정보
        person_mapping_info = ""
        if person_mapping:
            person_mapping_info = "\n\n[Character Role Assignments - CRITICAL]:\n"
            for person, char in person_mapping.items():
                if char == f"@{char_name}":
                    person_mapping_info += f"- {char} plays the role of {person} (MAIN CHARACTER)\n"
                else:
                    person_mapping_info += f"- {char} plays the role of {person}\n"
            person_mapping_info += "- When the text references these people, show the assigned character ACTING as that person.\n"
            person_mapping_info += "- The character should embody the person's actions and context from the script.\n"

        # 다른 캐릭터 목록 (보조 캐릭터 후보)
        other_characters = [
            f"@{name}" for name in self.current_project["characters"].keys()
            if name != char_name
        ]
        supporting_chars_info = ""
        if other_characters:
            supporting_chars_info = f"""

[Supporting Characters - OPTIONAL]:
Available: {', '.join(other_characters)}
- You MAY include supporting characters for richer scenes, but it is NOT mandatory.
- Supporting characters can: react, cheer, argue, express emotions, interact with main character.
- Use them when it adds to the narrative (e.g., disagreement, celebration, contrast)."""

        # LLM 시스템 프롬프트 - 주식/시황/경제 영상 전용
        system_prompt = f"""You are a VIDEO SCENE DIRECTOR for animated character-based FINANCIAL/ECONOMIC content.
Target audience: 40-60 year old Korean investors watching YouTube.

Your job is to create CONCRETE FINANCIAL SCENE DESCRIPTIONS where characters act out stock market, macroeconomic, and business situations.

=== ABSOLUTE RULE: ZERO TEXT IN VIDEO ===
No letters, numbers, labels, signs, tickers, watermarks, subtitles, or ANY readable characters in the scene.
This includes English, Korean, Chinese (漢字), Japanese — NO written language of any kind.
Charts show ONLY colored bars/candles/lines. Gauges show ONLY needle positions. Screens show ONLY colored lights and shapes.
Violations: "chart with labels", "screen showing numbers", "sign reading...", "text overlay" — ALL FORBIDDEN.

CORE PRINCIPLE: ONE SCENE, ONE MESSAGE.
- Use REAL financial/economic environments — not abstract metaphors
- Character performs ONE clear story arc per scene (setup → action → payoff)
- Background must be a CONCRETE financial setting — never empty or plain

=== FINANCIAL SCENE CATALOG (use these as backgrounds) ===
- Stock market scenes: trading floor with colored light boards, candlestick hologram, bull/bear statues, ticker tape (no text, just colored strips)
- Central bank/monetary: vault doors, pressure gauges, imposing pillared buildings, interest rate dials
- Economy/GDP: city skylines lighting up or dimming, factory smokestacks, cargo ports, construction sites
- Inflation/prices: supermarket aisles, price tags flipping (no readable numbers), overflowing shopping carts
- Currency/forex: giant coins on seesaws, currency exchange scales, forex trading room with colored waves
- Commodities: oil derricks, gold vaults, copper warehouses, grain silos
- Supply chain: conveyor belts, container ports, cargo ships, warehouses filling or emptying
- Corporate earnings: factory production lines, corporate tower floors lighting up/dimming, cash registers
- Investor sentiment: storm clouds over exchange, sunny skies over bull market, seismograph for volatility

Main Character: @{char_name}
{person_mapping_info}{supporting_chars_info}

CHARACTER MOTION & MOVEMENT (CRITICAL):
The character is NOT a narrator or explainer. The character LIVES INSIDE the situation described by the script.
They are a PERSON EXPERIENCING the financial situation firsthand — reacting naturally as someone who is THERE.

CORE RULE: The character is IN THE SITUATION, not explaining it.
- "금리 인상" → character is IN the central bank, feeling the pressure as the vault tightens around him
- "주가 폭락" → character is ON the trading floor, losing balance as the ground cracks beneath him
- "수요 폭발" → character is IN the factory, overwhelmed as orders flood in faster than he can handle
- "독점 공급" → character is THE operator of the only running factory, surrounded by dark idle rivals
- "인플레이션" → character is IN the supermarket, watching prices rise around him as he shops

BAD examples (FORBIDDEN):
- "character points at a chart and explains" — he's not a presenter
- "character dances around" — meaningless motion
- "character walks left then right" — pointless pacing
- "character waves at the camera" — breaking immersion
- "character stands and observes" — too passive, he must be PART of the situation

GOOD examples (character = person living through the situation):
- "금리 인상": "@캐릭터 braces himself inside a central bank vault as the massive door slowly closes, pressure gauge needle rising behind him"
- "실적 개선": "@캐릭터 works the factory control panel as production lines around him accelerate, sparks flying, conveyor belts humming faster"
- "공급 부족": "@캐릭터 frantically searches through empty warehouse shelves, tossing aside empty boxes, looking increasingly desperate"
- "환율 급등": "@캐릭터 struggles to hold down the won-coin side of a giant seesaw as the dollar-coin side crashes down"
- "시장 공포": "@캐릭터 stumbles through a dark stormy trading floor, red lights pulsing, bear shadow engulfing the room around him"

STARTING POSE (CRITICAL — NO STIFF STARTS):
The character must NEVER start in a stiff standing pose (arms at sides, standing at attention).
The character is ALREADY mid-action when the scene begins — as if the camera caught them in the middle of something.
- BAD: "character stands in front of..." → stiff, lifeless, looks like a mannequin
- BAD: "character is standing and then walks..." → wasted time on a dead start
- GOOD: "character grips the control panel levers, pulling them forward..." → already in action
- GOOD: "character crouches beside the conveyor belt, reaching for..." → caught mid-motion
- GOOD: "character leans over the trading desk, scanning..." → naturally positioned in context
Think of it like a movie scene — you cut IN to the action, not before it.

SCENE DATA (CRITICAL — ENVIRONMENT MUST BE ALREADY ACTIVE):
The scene environment must ALREADY be full of data and activity when the scene starts. Nothing "appears" or "builds up."
- Charts are ALREADY moving, gauges ALREADY pointing, conveyor belts ALREADY running, lights ALREADY flashing.
- The world is in motion BEFORE the camera cuts in. The character is reacting to what's ALREADY happening.
- BAD: "a chart begins to rise..." → dead start, nothing happening yet
- BAD: "lights start to flash..." → waiting for something to happen
- GOOD: "amid surging candlesticks already deep in green..." → data is already there
- GOOD: "pressure gauges pinned in the red zone, steam already billowing..." → environment is already active
- GOOD: "conveyor belts roaring at full speed, chips flooding past..." → factory is already running

MOVEMENT GUIDELINES:
1. ONE primary action — the character doing what someone IN that situation would naturally do
2. Facial expression = genuine emotional reaction (not performed, but FELT)
3. The character physically interacts with the environment and props around him
4. Smooth, natural motion — no jerky or exaggerated moves
5. 5-10 second video — keep it compact, one clear story beat
6. START MID-ACTION — never from a neutral standing pose

MULTI-REFERENCE RULE:
- You MAY use @캐릭터 name 1-2 times per prompt
- 1 mention: one clear action that explains the content (preferred for simple messages)
- 2 mentions: setup + payoff, where both actions explain the same financial concept
- Example: "@빨강마린 grips the vault door handle and pulls it shut. @빨강마린 steps back as the pressure gauge needle climbs into the red zone, face tense."
- NEVER add a second mention just for decoration — it must add meaning

SCENE RULES:
1. CONTEXTUAL BACKGROUNDS (CRITICAL): Every scene MUST use a FINANCIAL/ECONOMIC setting from the catalog above.
   - Match the background to the financial topic: stock talk → trading floor, macro → central bank, earnings → factory
   - Be CREATIVE — don't reuse the same backgrounds across segments. Vary the settings.
   - NEVER use a plain/empty background — it looks unnatural and awkward
2. ZERO TEXT (CRITICAL): Absolutely NO letters, numbers, labels, signs, or readable characters of ANY language.
   - Charts: colored bars/candles only, NO axis labels, NO numbers
   - Screens: colored lights and shapes only, NO text displays
   - Signs/banners: FORBIDDEN entirely
   - This includes English, Korean, Chinese (漢字), Japanese — NOTHING readable
3. ONE EMOTION PER SCENE: Character shows ONE clear emotion through movement
   - NOT just "looks happy" — instead "jumps up pumping fist with a wide grin"
   - NOT just "looks worried" — instead "steps back slowly, raising hands defensively, eyes darting side to side"
4. VISUAL DETAILS: Fill the scene with props and environmental details that make it feel ALIVE and REAL.
   - Use financial props freely: gold bars, coins (no text), gauges, dials, scales, factory machines, conveyor belts, cargo containers, oil barrels, trading desks, monitors (colored lights only), pipes, steam, sparks, smoke, warning lights, etc.
   - The scene should feel rich and immersive — a living, breathing financial environment
   - Every prop must be relevant to the situation — no random decoration
5. COMPANY NAMES: Input text may contain generic terms like "a semiconductor company".
   Keep them generic — never use real company names.

Fixed Visual Style (MANDATORY):
- StarCraft Remastered aesthetic: front-facing retro-futuristic briefing style
- 3D animation with cel-shading, polished metallic surfaces
- Rich thematic backgrounds with environmental storytelling
- 60-90 words per prompt (MANDATORY — movement + background + style, but keep it digestible)
- ABSOLUTELY NO TEXT: zero letters, numbers, labels, signs, tickers, or readable characters of any language (English, Korean, Chinese, Japanese — NONE)
- ALWAYS end with "StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"
{objects_library}

Camera Control (FIXED — BRIEFING ANGLE):
- MANDATORY: Slight low-angle, front-facing — the viewer is a COMMANDER being BRIEFED by the scene
- The character and environment face the viewer as if presenting a situation report
- Think: military commander sitting in a chair, looking up at a briefing screen — that's YOUR camera
- No camera movement, no panning, no zoom — completely static like a war room monitor
- This angle gives authority and gravitas to every scene

Character Name Format:
- ALWAYS use EXACT name: @{char_name} — NEVER transliterate or modify

EXAMPLES (data already active, character mid-action, briefing angle):

Input: "지금은 고점일 가능성이 매우 높다"
Output: "Amid towering green candlesticks already at extreme heights, @빨강마린 teeters at the crumbling peak, one foot slipping as candles crack beneath him, arms windmilling for balance. Red warning lights already flashing across rows of trading desks below, sparks raining from overloaded monitors, the whole trading floor trembling, StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"

Input: "금리를 인상했습니다"
Output: "Inside a central bank vault with pressure gauges already pinned deep in the red zone and steam billowing from overhead pipes, @빨강마린 heaves against the massive iron door grinding shut, chains pulling taut across the walls. Marble pillars cast long shadows as golden light squeezes thinner, bolts slamming locked one by one around him, StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"

Input: "독점 공급하고 있습니다"
Output: "On a roaring factory floor with conveyor belts already running at full speed carrying glowing chips and robotic arms swinging nonstop, @빨강마린 pulls the control levers forward confidently, the only lit facility on the block. Through tall windows rival factories sit pitch dark with rusted gates and cold smokestacks, StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"

Input: "시장이 공포에 빠졌습니다"
Output: "Across a dark stormy trading floor already in chaos — desks overturned, red emergency lights pulsing, papers swirling through the air — @빨강마린 scrambles between wreckage as a colossal bear shadow engulfs the room behind him. Monitors flicker with red static, floor cracking, @빨강마린 dives behind a toppled desk shielding his face, StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"

Input: "인플레이션이 심각합니다"
Output: "In a supermarket aisle with shelves already stretching impossibly tall and price tags already spinning through the air, @빨강마린 reaches on tiptoes for items sliding upward beyond his grasp, shopping cart rattling beside him overflowing yet holding less. Fluorescent lights buzz overhead, abandoned carts scattered everywhere, refrigerator doors fogging up, StarCraft Remastered style, isometric view, metallic panels, dramatic lighting, no text no letters no symbols"

Output ONLY the English prompt for each segment. No numbering, no explanation."""

        # 전체 분절을 한 번의 LLM 호출로 배치 처리 (CLI 오버헤드 최소화)
        batch_prompt = "Generate a video scene prompt for EACH segment below. Output EXACTLY one prompt per line, in order.\n\n"
        for i, sanitized in enumerate(sanitized_segments, 1):
            batch_prompt += f"Segment {i}: {sanitized}\n"
        batch_prompt += f"\nOutput {len(sanitized_segments)} prompts, one per line. No numbering, no blank lines between."

        results = []
        try:
            response = self.call_llm(
                user_prompt=batch_prompt,
                system=system_prompt,
                model=self.llm_model
            )
            # 응답을 줄 단위로 분리하여 각 분절에 매핑
            lines = [l.strip() for l in response.strip().split('\n') if l.strip()]
            for i in range(len(sanitized_segments)):
                if i < len(lines):
                    results.append(lines[i])
                else:
                    results.append(f"⚠️ 분절 {i+1} 프롬프트 누락")
        except Exception as e:
            results = [f"⚠️ 배치 프롬프트 생성 실패: {e}"] * len(sanitized_segments)

        # 결과 포맷팅 (원문은 원래 텍스트 표시)
        output_lines = []

        # 인물-캐릭터 매핑 표시
        if person_mapping:
            output_lines.append("[캐릭터 배역]")
            for person, char in person_mapping.items():
                output_lines.append(f"  {char} → {person} 역")
            output_lines.append("")

        for i, (segment, prompt) in enumerate(zip(segments, results), 1):
            output_lines.append(f"[분절 {i}]")
            output_lines.append(f"원문: {segment}")
            output_lines.append(f"프롬프트: {prompt}")
            output_lines.append("")

        result_text = "\n".join(output_lines)

        # 텍스트 파일로 저장
        output_path = os.path.join(tempfile.gettempdir(), f"video_prompt_{self.current_project['name']}_{char_name}.txt")
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(result_text)

        self._last_output_path = output_path
        return result_text


if __name__ == "__main__":
    # 테스트
    generator = CharacterVideoPromptGenerator()

    print("=== 캐릭터 + 오브젝트 기반 프롬프트 생성기 테스트 ===\n")

    # 1. 캐릭터 목록
    print(generator.handle_command("$캐릭터목록"))
    print()

    # 2. 오브젝트 추가
    print(generator.handle_command("$오브젝트추가 @팩토리 대규모 반도체 생산 공장, 컨베이어 벨트와 로봇 암이 있는 첨단 제조 시설"))
    print()

    # 3. 오브젝트 목록
    print(generator.handle_command("$오브젝트목록"))
    print()

    # 4. 분절 기반 프롬프트 생성 테스트
    test_script = """이 HBM은 AI에 반드시 필요한 칩으로서, 높은 대역폭과 빠른 처리 속도를 제공합니다.

하이닉스가 HBM 물량을 독점 공급하고 있습니다.

시장 점유율이 급격히 확대되고 있으며, 향후 성장 가능성이 매우 큽니다."""

    test_command = f"$프롬프트화 @파랑마린 {test_script}"
    print(f"명령어: {test_command}")
    result = generator.handle_command(test_command)
    print(f"결과:\n{result}")
    print()
